#!/usr/bin/env python3
"""Exposed paper diagnostic; reads saved parquet files, never live databases."""
import collections, csv, gzip, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
TRACK = ROOT / 'research/cbb_track_2026-11-30/data'
PRICE = ROOT / 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'
SCHEDULES = [ROOT / f'data/cbb/schedule_{y}.parquet' for y in range(2023, 2028)]
paths = [TRACK/'scored_contracts.parquet', TRACK/'forecasts.parquet', TRACK/'games.parquet', TRACK/'city_geocode_coverage.csv', PRICE, *SCHEDULES]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

games = pd.read_parquet(paths[2], columns=['game_id','season','start_utc','neutral','final','home_id','away_id','home_name'])
games['gid'] = games.game_id.astype(str)
games['start'] = pd.to_datetime(games.start_utc, utc=True)
games = games[~games.gid.duplicated(False)].set_index('gid')
parts=[]
for p in SCHEDULES:
    s=pd.read_parquet(p,columns=['game_id','start_date','neutral_site','venue_id','venue_address_city','venue_address_state','home_id','away_id'])
    s['start']=pd.to_datetime(s.start_date, utc=True, errors='coerce'); parts.append(s)
sched=pd.concat(parts,ignore_index=True).drop_duplicates('game_id',keep='last')
sched=sched[sched.start.notna()].sort_values(['start','game_id'])
geo=pd.read_csv(paths[3]).fillna('')
geo_map={(str(r.city).lower(),str(r.state).upper()):(r.lat,r.lon,r.match) for r in geo.itertuples()}
def location(r):
    return geo_map.get((str(r.venue_address_city).lower() if pd.notna(r.venue_address_city) else '',str(r.venue_address_state).upper() if pd.notna(r.venue_address_state) else ''),('', '', 'missing'))
def distance(a,b):
    lat1,lon1,lat2,lon2=map(math.radians,(float(a[0]),float(a[1]),float(b[0]),float(b[1])))
    v=math.sin((lat2-lat1)/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2*3958.8*math.asin(math.sqrt(min(1,max(0,v))))
last={}; travel={}; schedule={}; history=collections.defaultdict(list)
for r in sched.itertuples():
    gid=str(r.game_id); place=location(r); schedule[gid]=r
    try: valid=math.isfinite(float(place[0])) and math.isfinite(float(place[1]))
    except (ValueError,TypeError): valid=False
    h=last.get(int(r.home_id)); a=last.get(int(r.away_id)) if pd.notna(r.away_id) else None
    if valid and h and a: travel[gid]=(distance(h,place),distance(a,place),place[2])
    if r.neutral_site == False and valid: last[int(r.home_id)] = place
    if gid in games.index and r.neutral_site == True and pd.notna(r.venue_id):
        g=games.loc[gid]
        if g['final'] == True and g['neutral'] == True and g['start']==r.start and int(g['home_id'])==int(r.home_id) and int(g['away_id'])==int(r.away_id):
            for team in (r.home_id,r.away_id): history[(int(team),int(r.venue_id))].append((r.start,gid))

priced=pd.read_parquet(paths[0]); priced=priced[(priced.phase=='replay_2026') & (priced.family=='winner')].copy()
forecast=pd.read_parquet(paths[1],columns=['game_id','home_travel_miles','away_travel_miles']); forecast['gid']=forecast.game_id.astype(str); forecast=forecast[~forecast.gid.duplicated(False)].set_index('gid')
raw=pd.read_parquet(PRICE,columns=['ticker','game_id','series','horizon','scheduled_start_utc','candle_end_utc','yes_sub_title','yes_ask','result'])
raw=raw[(raw.series=='KXNCAAMBGAME')&(raw.horizon=='last')].copy(); raw=raw[~raw.ticker.duplicated(False)].set_index('ticker')
counts=collections.Counter(); rows=[]
for q in priced.itertuples():
    counts['saved_winner_rows']+=1; gid=str(q.game_id)
    if gid not in games.index or gid not in schedule or gid not in forecast.index or q.ticker not in raw.index: counts['missing_or_ambiguous_join']+=1; continue
    g=games.loc[gid]; s=schedule[gid]; k=raw.loc[q.ticker]; start=g['start']; t=pd.to_datetime(q.start_utc,utc=True,errors='coerce'); kt=pd.to_datetime(k.scheduled_start_utc,utc=True,errors='coerce'); candle=pd.to_datetime(k.candle_end_utc,utc=True,errors='coerce')
    if not (pd.Timestamp('2026-11-01',tz='UTC')<=start<=pd.Timestamp('2026-11-28T19:00Z') and start==t==kt==s.start and candle<start): counts['time_filter']+=1; continue
    if not (g['neutral']==True and s.neutral_site==True and pd.notna(s.venue_id) and int(g['home_id'])==int(s.home_id) and int(g['away_id'])==int(s.away_id)): counts['not_neutral_or_identity_mismatch']+=1; continue
    if str(k.game_id)!=gid or str(k.yes_sub_title)!=str(g['home_name']): counts['not_exact_home_winner']+=1; continue
    if k.result not in ('yes','no') or int(k.result=='yes')!=q.y or not (0<float(q.model)<1 and 0<float(q.ask)<1) or abs(float(k.yes_ask)-float(q.ask))>1e-9: counts['invalid_price_result']+=1;continue
    if gid not in travel: counts['missing_travel']+=1;continue
    hm,am,how=travel[gid]; ff=forecast.loc[gid]
    if not (math.isfinite(float(ff.home_travel_miles)) and math.isfinite(float(ff.away_travel_miles)) and abs(hm-float(ff.home_travel_miles))<1e-4 and abs(am-float(ff.away_travel_miles))<1e-4): counts['travel_reconstruction_mismatch']+=1;continue
    prior=[]
    for team in (s.home_id,s.away_id):
        prior.append([{'game_id':pgid,'start':pt.isoformat()} for pt,pgid in history.get((int(team),int(s.venue_id)),[]) if start-pd.Timedelta(days=7)<=pt<start and pt.date()<start.date()])
    f=int(bool(prior[0]))-int(bool(prior[1])); d=float(np.clip((am-hm)/1000,-3,3)); x=f*d; model=float(q.model)
    rows.append({'gid':gid,'ticker':q.ticker,'start':start.isoformat(),'date':str(start.date()),'candle':candle.isoformat(),'venue_id':int(s.venue_id),'home_id':int(s.home_id),'away_id':int(s.away_id),'home_prior':prior[0],'away_prior':prior[1],'home_miles':hm,'away_miles':am,'geocode_match':how,'f':f,'d':d,'x':x,'y':int(q.y),'model':model,'ask':float(q.ask),'positive':float(expit(logit(model)+.15*x)),'negative':float(expit(logit(model)-.15*x)),'positive_main':float(expit(logit(model)+.15*f)),'negative_main':float(expit(logit(model)-.15*f))})
duplicates=collections.Counter(r['gid'] for r in rows)
counts['ambiguous_home_winner_games']=sum(v>1 for v in duplicates.values()); rows=[r for r in rows if duplicates[r['gid']]==1]; counts['eligible']=len(rows)
def loss(p,y):
    p=np.asarray(p);y=np.asarray(y);q=np.clip(p,.001,.999);return (p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)
result={'sha256':{str(p.relative_to(ROOT)):sha(p) for p in paths},'counts':dict(counts),'n':len(rows),'games':len({r['gid'] for r in rows}),'dates':len({r['date'] for r in rows}),'hits':sum(r['y'] for r in rows),'nonzero_interaction':sum(abs(r['x'])>1e-12 for r in rows),'f_nonzero':sum(r['f']!=0 for r in rows),'metrics':{},'differences':{}}
if rows:
    y=np.array([r['y'] for r in rows]); losses={}
    for key in ('model','ask','positive','negative','positive_main','negative_main'):
        p=np.array([r[key] for r in rows]); b,l=loss(p,y);losses[key]=(b,l);result['metrics'][key]={'mean':float(p.mean()),'brier':float(b.mean()),'logloss':float(l.mean())}
    for left,right in [('model','ask'),('positive','ask'),('negative','ask'),('positive','positive_main'),('negative','negative_main')]:
        db=losses[left][0]-losses[right][0]; dl=losses[left][1]-losses[right][1]; v={'brier':float(db.mean()),'logloss':float(dl.mean())}
        if len(rows)>=10:
            rng=np.random.default_rng(233); idx=rng.integers(0,len(rows),(5000,len(rows)));v['brier_ci95']=np.quantile(db[idx].mean(axis=1),[.025,.975]).tolist();v['logloss_ci95']=np.quantile(dl[idx].mean(axis=1),[.025,.975]).tolist()
        result['differences'][left+'_minus_'+right]=v
clock=ROOT/'research/model_continuous/round_158/corrected_rows.csv.gz'; prev=json.loads((ROOT/'research/model_continuous/round_158/corrected_results.json').read_text());n=0;gids=set();b=0.;l=0.
with gzip.open(clock,'rt',newline='') as fh:
    for r in csv.DictReader(fh):
        yi=int(r['y']);p0=float(r['p_ignore']);p1=float(r['p_clock']);bb,ll=loss(np.array([p0,p1]),np.array([yi,yi]));b+=bb[1]-bb[0];l+=ll[1]-ll[0];n+=1;gids.add(r['gid'])
assert n==prev['overall']['n'] and len(gids)==prev['overall']['games'] and prev['n_ask']==0
assert abs(b/n-prev['overall']['brier_clock_minus_ignore'])<1e-10 and abs(l/n-prev['overall']['ll_clock_minus_ignore'])<1e-10
result['clock']={'sha256':sha(clock),'n':n,'games':len(gids),'timed_asks':prev['n_ask'],'brier_difference':b/n,'logloss_difference':l/n}
(HERE/'rows.json').write_text(json.dumps(rows,indent=2)+'\n');(HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2,sort_keys=True))
