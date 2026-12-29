#!/usr/bin/env python3
"""Freeze the next CBB cohort without reading settlements; paper research only."""
import csv, hashlib, json, re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path('/workspace/master-betting')
OUT=ROOT/'research/model_continuous/freeze_2026-12-02'
assert not OUT.exists(), 'Never overwrite a sealed freeze'
CUTOFF=datetime.now(timezone.utc)
PT=ZoneInfo('America/Los_Angeles')
D='2026-12-02'
MODEL='b7605f8c72a1c8952e1e7ff691af024c4f39b1a8ba6dbe9d979632a3c698462f'
PARAM='15853add5f6485aa3382c19079886d3689779c8dc200b4411e79082a5df812da'
paths={'schedule':'data/cbb/scoreboard_20261202.json','forecast':'research/cbb_track_2026-11-30/shadow/forecasts.jsonl','mapping':'research/cbb_track_2026-11-30/shadow/quotes.jsonl','asks':'research/ncaab/capture/quotes.jsonl','params':'data/iteration/cal_blend_v1.json'}
# Read each input once so the digest identifies the exact bytes used, even if an append occurs later.
raw={k:(ROOT/p).read_bytes() for k,p in paths.items()}
hashval=lambda b:hashlib.sha256(b).hexdigest()
assert hashval(raw['params'])==PARAM and json.loads(raw['params'])['live'] is False
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def norm(s): return re.sub('[^a-z0-9]','',str(s).lower())
def lines(k):
    for b in raw[k].splitlines():
        if b.strip(): yield json.loads(b)
fore={}
for f in lines('forecast'):
    if f.get('pacific_date')!=D or f.get('model_id')!='cbb_track_travel_v1_2026-11-30' or f.get('frozen_model_sha256')!=MODEL or not f.get('price_free'): continue
    t=dt(f['observed_at']); start=dt(f['start_utc']); k=str(f['game_id'])
    if t<=CUTOFF and t<start and (k not in fore or t>dt(fore[k]['observed_at'])): fore[k]=f
mapping=defaultdict(dict)
for q in lines('mapping'):
    k=str(q['game_id']); f=fore.get(k)
    if not f or q.get('run_id')!=f['run_id'] or q.get('family')!='winner' or q.get('side')!='yes' or q.get('series')!='KXNCAAMBGAME': continue
    t=dt(q['observed_at'])
    if t>CUTOFF or t>=dt(f['start_utc']) or q.get('market_status')!='active': continue
    title=norm(q.get('yes_sub_title','')); h=norm(f['home']); ha=norm(f['home_abbr']); a=norm(f['away']); aa=norm(f['away_abbr'])
    hm=bool(title and (title==h or title==ha or title in h or h in title)); am=bool(title and (title==a or title==aa or title in a or a in title))
    if hm and not am and q.get('model_p') is not None and abs(q['model_p']-f['p_home_win'])<1e-12:
        prev=mapping[k].get(q['ticker'])
        if not prev or t>dt(prev['observed_at']): mapping[k][q['ticker']]=q
wanted={ticker for v in mapping.values() for ticker in v}
asks={}
for q in lines('asks'):
    ticker=q.get('ticker')
    if ticker not in wanted or not q.get('observed_at'):continue
    t=dt(q['observed_at'])
    if t<=CUTOFF and (ticker not in asks or t>dt(asks[ticker]['observed_at'])):asks[ticker]=q
rows=[]; evidence={}
def bucket(p): return '<70' if p<.7 else '70-90' if p<=.9 else '>90'
for e in json.loads(raw['schedule'])['events']:
    start=dt(e['date'])
    if start.astimezone(PT).date().isoformat()!=D:continue
    competitors=e['competitions'][0]['competitors']; home=next(x['team']['shortDisplayName'] for x in competitors if x['homeAway']=='home'); away=next(x['team']['shortDisplayName'] for x in competitors if x['homeAway']=='away')
    k=str(e['id']); eligible=start>CUTOFF and e['status']['type']['name']=='STATUS_SCHEDULED'
    f=fore.get(k) if eligible else None
    if f and dt(f['start_utc'])!=start: f=None
    q=next(iter(mapping[k].values())) if f and len(mapping[k])==1 else None
    a=asks.get(q['ticker']) if q else None
    price=a.get('ya') if a and a.get('status')=='active' and dt(a['observed_at'])<start else None
    if not isinstance(price,(float,int)) or not 0<price<1:price=None
    p=f['p_home_win'] if f else None
    if p is not None and not 0<p<1: p=None; f=None; q=None; a=None; price=None
    note=[]
    if not eligible:note.append('scheduled tip passed or not scheduled at cutoff')
    elif not f:note.append('no matching price-free forecast with the same scheduled start')
    elif not q:note.append('no unique home winner ticker in matching run')
    if eligible and q and price is None:note.append('no valid active exact-side capture ask')
    rows.append(dict(status='INCLUDED' if eligible else 'EXCLUDED',sport='NCAAB',game_id=k,away=away,home=home,tip_pt=start.astimezone(PT).isoformat(),selection='home team wins',ticker=q['ticker'] if q else '',side='YES',model_p=p if p is not None else '',bucket=bucket(p) if p is not None else '',ask=price if price is not None else '',ask_observed_at=a['observed_at'] if price is not None else '',model_observed_at=f['observed_at'] if f else '',model_source='cbb_track_travel_v1 shadow; cal_blend passthrough' if f else '',note='; '.join(note)))
    evidence[k]={'schedule':{'id':k,'date':e['date'],'status':e['status']['type']['name'],'home':home,'away':away},'forecast':f,'mapping':q,'ask':a if price is not None else None,'matching_tickers':sorted(mapping[k]) if f else []}
rows.sort(key=lambda r:(r['tip_pt'],r['sport'],r['game_id']))
assert len({r['game_id'] for r in rows})==len(rows)
OUT.mkdir()
fields=['status','sport','game_id','away','home','tip_pt','selection','ticker','side','model_p','bucket','ask','ask_observed_at','model_observed_at','model_source','note']
with (OUT/'freeze.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader();w.writerows(rows)
manifest={'cutoff_utc':CUTOFF.isoformat(),'source_sha256':{paths[k]:hashval(v) for k,v in raw.items()},'model_sha256':MODEL,'evidence':evidence}
(OUT/'evidence.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
inc=[r for r in rows if r['status']=='INCLUDED']; mod=[r for r in inc if r['model_p']!='']; paired=[r for r in mod if r['ask']!='']
print(json.dumps({'cutoff':CUTOFF.isoformat(),'rows':len(rows),'included':len(inc),'excluded':len(rows)-len(inc),'model':len(mod),'priced_model':len(paired),'unpriced_model':len(mod)-len(paired),'without_model':len(inc)-len(mod),'buckets_priced':dict(Counter(r['bucket'] for r in paired)),'earliest_tip':min((r['tip_pt'] for r in inc), default=None),'ambiguous_mapping':sum(len(evidence[r['game_id']]['matching_tickers'])>1 for r in inc)},indent=2))
