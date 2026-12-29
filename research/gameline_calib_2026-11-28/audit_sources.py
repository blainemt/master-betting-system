#!/usr/bin/env python3
"""One bounded source extract and descriptive audit, no order/forecast production."""
import collections, datetime as dt, gzip, json, re, sqlite3
from pathlib import Path
import pandas as pd
R=Path('/workspace/master-betting'); OUT=R/'research/gameline_calib_2026-11-28'
if (OUT/'source_slice.json.gz').exists() or (OUT/'source_audit.json').exists():
    raise SystemExit('Source extract already exists; refusing to overwrite it')

def parse(s):
    if not s or pd.isna(s): return None
    try:
        x=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
        return x if x.tzinfo else None
    except ValueError:return None

def clean(v):
    if pd.isna(v):return None
    return v.item() if hasattr(v,'item') else v

cols=['sport','gid','date','market','selection','team','line','complement','p','outcome','source','issued_at','start_utc','phase','ticker','source_type','home_mean','away_mean','model_version']
f=pd.read_parquet(R/'research/gamelines_rebuild_2026_11_04/issued_forecasts.parquet',columns=cols)
f=f[f.sport.isin(['nba','nhl']) & (f.phase=='pregame') & (f.source_type=='model') & f.ticker.notna()]
c=sqlite3.connect('file:'+str(R/'data/snapshots.db')+'?mode=ro',uri=True)
c.row_factory=sqlite3.Row
quotes={}
for gid in sorted(f.gid.dropna().unique()):
    wanted=set(f.loc[f.gid==gid,'ticker'])
    for row in c.execute("select event_id,ticker,market,line,yes_bid,yes_ask,no_bid,no_ask,start_utc,fetched_at from kalshi_ladder_snapshot where event_id=?",(str(gid),)):
        if row['ticker'] in wanted:
            quotes.setdefault((str(gid),row['ticker']),[]).append(dict(row))
c.close()
records=[]
for r in f.to_dict('records'):
    r={k:clean(v) for k,v in r.items()}; issued=parse(r['issued_at']);start=parse(r['start_utc']); eligible=[]
    for q in quotes.get((str(r['gid']),r['ticker']),[]):
        fetched=parse(q['fetched_at']);qs=parse(q['start_utc'])
        if issued and start and fetched and qs and qs==start and issued<=fetched<=start-dt.timedelta(minutes=30): eligible.append(q)
    r['last_time_eligible_quote']=max(eligible,key=lambda q:q['fetched_at']) if eligible else None
    records.append(r)
legs=json.loads((R/'research/strategy_lab/real_legs_graded.json').read_text())
# Preserve previous source's deduplication and broad family definition; these are selected ticket legs, not a census.
unique={}
for x in legs:
    if x.get('sport') in ('nba','nhl','nfl') and x.get('hit') in (0,1) and x.get('p') is not None and x.get('ask') is not None and 0<x['ask']<1 and any(k in x.get('ticker','').split('-')[0] for k in ('GAME','SPREAD','TOTAL')):
        unique[(x['date'],x['ticker'],x['side'])]=x
legs=list(unique.values())
with gzip.open(OUT/'source_slice.json.gz','xt',encoding='utf-8') as w:json.dump({'issued_pregame':records,'selected_ticket_legs':legs},w,separators=(',',':'),allow_nan=False)

def desc(z):
    games={r['ticker'].split('-')[1] for r in z if len(r['ticker'].split('-'))>1}
    return {'contracts':len(z),'games_by_event_ticker':len(games),'dates':len({r['date'] for r in z}),'hit_rate':sum(r['hit'] for r in z)/len(z) if z else None,'mean_model':sum(r['p'] for r in z)/len(z) if z else None,'mean_ask':sum(r['ask'] for r in z)/len(z) if z else None,'live_flagged':sum(bool(r.get('live')) for r in z)}
matched=[r for r in records if r['last_time_eligible_quote']]
summary={'archive_pregame_model_rows':len(records),'archive_pregame_model_games':len(set((r['sport'],r['gid']) for r in records)),'archive_counts_by_sport':dict(collections.Counter(r['sport'] for r in records)), 'matching_time_eligible_row_occurrences':len(matched),'matching_time_eligible_unique_contracts':len(set((r['sport'],r['gid'],r['ticker']) for r in matched)), 'matching_time_eligible_games':len(set((r['sport'],r['gid']) for r in matched)), 'matching_by_sport':dict(collections.Counter(r['sport'] for r in matched)), 'archive_dates':sorted(set(r['date'] for r in records)), 'nba_selected_ticket_p95':desc([r for r in legs if r['sport']=='nba' and r['p']>=.95]),'nfl_selected_ticket_p80_90':desc([r for r in legs if r['sport']=='nfl' and .8<=r['p']<=.9]), 'selected_game_legs_by_sport':{s:desc([r for r in legs if r['sport']==s]) for s in ('nba','nhl','nfl')},'note':'Matching checks only IDs and timestamps; model provenance, settlement semantics, side, bid/ask validity and season independence remain unaudited.'}
(OUT/'source_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
