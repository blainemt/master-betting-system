#!/usr/bin/env python3
"""Independent custody/row verification; reads no results or outcomes."""
import datetime as dt,gzip,hashlib,json,math,re
from pathlib import Path
from zoneinfo import ZoneInfo
p=Path(__file__).resolve().parent
r=json.loads((p/'capture_summary.json').read_text()); sources={}
for receipt in r['receipts']:
    raw=gzip.decompress((p/(receipt['label']+'.json.gz')).read_bytes())
    assert hashlib.sha256(raw).hexdigest()==receipt['sha256'] and len(raw)==receipt['bytes']
    sources[receipt['label']]=json.loads(raw)
games={e['event_ticker'].split('-',1)[1]:e for e in sources['KXNCAAMBGAME_0']['events']}
totals={e['event_ticker'].split('-',1)[1]:e for e in sources['KXNCAAMBTOTAL_0']['events']}
schedule={str(e['id']):e for e in sources['schedule']['events']}
cutoff=dt.datetime.fromisoformat(r['cutoff_utc']); ids=set(); mins=[]
def norm(s):return re.sub('[^a-z0-9]','',str(s).casefold())
def val(m,k):return float(m[k+'_dollars']) if m.get(k+'_dollars') is not None else float(m[k])/100
for row in r['candidates']:
    assert row['game_id'] not in ids;ids.add(row['game_id'])
    sch=schedule[row['game_id']]; start=dt.datetime.fromisoformat(sch['date'].replace('Z','+00:00'))
    assert sch['status']['type']['state']=='pre' and row['start_utc']==start.isoformat()
    mins.append((start-cutoff).total_seconds()/60);assert mins[-1]>=95
    game=games[row['event_suffix']]; total=totals[row['event_suffix']]
    teams=[]
    for comp in sch['competitions'][0]['competitors']:
        team=comp['team']; teams.append({norm(team.get(k,'')) for k in ('displayName','shortDisplayName','location','name')})
    names=list(row['game_quotes']);assert len(names)==2
    assert (names[0] in teams[0] and names[1] in teams[1]) or (names[1] in teams[0] and names[0] in teams[1])
    for name,entry in row['game_quotes'].items():
        m=next(m for m in game['markets'] if m['ticker']==entry['ticker']);assert norm(m['yes_sub_title'])==name
        assert val(m,'yes_ask')==entry['ask']
    asks=[entry['ask'] for entry in row['game_quotes'].values()]
    assert .80 <= max(asks) <= .99 and row['favorite_yes_ask']==max(asks)
    candidates=[]
    for m in total['markets']:
        if m.get('status') not in ('active','open') or not re.fullmatch(r'\s*[Oo]ver\s+(\d+\.5)\s*(?:points?)?\s*',m.get('yes_sub_title','')):continue
        try:a,b,bid=val(m,'yes_ask'),val(m,'no_ask'),val(m,'yes_bid')
        except (ValueError,TypeError,KeyError):continue
        if not(0<bid<=a<1 and 0<b<1 and a+b>=1-1e-9):continue
        if not m['ticker'].startswith(total['event_ticker']+'-') or m.get('event_ticker',total['event_ticker'])!=total['event_ticker']:continue
        candidates.append((abs(a-.5),m['ticker'],a,b))
    _,tick,a,b=min(candidates);assert tick==row['ticker'] and a==row['quote']['yes_ask'] and b==row['quote']['no_ask']
    assert abs(a/(a+b)-row['q'])<1e-12
    for x,key in ((.1,'forecast_plus'),(-.1,'forecast_minus')):
        assert abs(1/(1+math.exp(-(math.log(row['q']/(1-row['q']))+x)))-row[key])<1e-12
out={'hashes_checked':len(r['receipts']),'unique_games_checked':len(ids),'minimum_lead_minutes':min(mins) if mins else None,'yes_size_available':sum(c['quote']['yes_ask_size'] is not None for c in r['candidates']),'no_size_available':sum(c['quote']['no_ask_size'] is not None for c in r['candidates']),'selection_completeness_independently_verified':False,'no_outcomes_read':True}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
