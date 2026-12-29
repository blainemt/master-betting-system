import csv,json,gzip,sys,requests,time,collections
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());d=json.load(gzip.open(O/'paper_nov29_grades.json.gz','rt'));markets=d['markets']; paths={'nba':R/'research/ideas/PREREG_NBA750x_LEGS_2026-11-29_legs.csv','nfl':R/'research/ideas/PREREG_NFL_NO_LEGS_2026-11-29_legs.csv'};records={s:list(csv.DictReader(p.open())) for s,p in paths.items()};missing=sorted({r['ticker'] for rs in records.values() for r in rs}-markets.keys());sess=requests.Session();errors=[]
for i in range(0,len(missing),25):
 batch=missing[i:i+25]
 try:
  x=sess.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(batch),'limit':1000},timeout=20);x.raise_for_status()
  for a in x.json().get('markets',[]):
   if a.get('ticker') in batch:markets[a['ticker']]={k:a.get(k) for k in ('ticker','status','result','settlement_ts')}
 except requests.RequestException as e:errors.append(str(e)[:100])
 time.sleep(.35)
rng=np.random.default_rng(20261130);out={}
for sport,rs in records.items():
 rows=[];counts=collections.Counter()
 for x in rs:
  m=markets.get(x['ticker']);status=m.get('status') if m else None;result=m.get('result') if m else None
  if status not in ('settled','finalized') or result not in ('yes','no'):
   counts['missing_or_nonbinary']+=1;continue
  try:p=float(x['model_p' if sport=='nba' else 'paper_model_p']);a=float(x['live_ask'])
  except (ValueError,TypeError):counts['no_model_or_ask']+=1;continue
  if not(0<=p<=1 and 0<a<1):counts['invalid']+=1;continue
  y=int(result==x['side'].lower());market='PROP:'+x.get('series',x.get('market',''));q=cal_prob(p,a,sport,market,P);rows.append({'ticker':x['ticker'],'game':x['game'],'market':x.get('series',x.get('market','')),'p':p,'ask':a,'y':y,'prob':q,'settlement_ts':m.get('settlement_ts')})
 counts['eligible'] = len(rows)
 stats={}
 for market in sorted({r['market'] for r in rows}):
  rr=[r for r in rows if r['market']==market];groups=sorted({r['game'] for r in rr});z=[]
  for g in groups:
   v=[r for r in rr if r['game']==g];y=np.array([r['y'] for r in v]);a=np.clip([r['ask'] for r in v],.001,.999);q=np.clip([r['prob'] for r in v],.001,.999);z.append([len(v),sum((q-y)**2-(a-y)**2),sum(-y*np.log(q/a)-(1-y)*np.log((1-q)/(1-a)) )])
  z=np.array(z);t=z.sum(axis=0);ci=None
  if len(z)>1:
   z=z[rng.integers(0,len(z),(10000,len(z)))].sum(axis=1);ci=np.quantile(z[:,1:]/z[:,0,None],[.025,.975],axis=0).T.tolist()
  stats[market]={'n':len(rr),'games':len(groups),'brier':t[1]/t[0],'logloss':t[2]/t[0],'game_ci95':ci}
 out[sport]={'counts':dict(counts),'segments':stats,'rows':rows}
out={'sources':{k:str(v.relative_to(R)) for k,v in paths.items()},'initial_missing_tickers':len(missing),'errors':errors,'cohorts':out,'warning':'Current mapping replay. Asks are recorded estimates, not necessarily fills. Ticket cohort may overlap paper. Prereg scoring questions differ; this is a mapping diagnostic.'}
(O/'ticket_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({s:{'counts':v['counts'],'segments':v['segments']} for s,v in out['cohorts'].items()},indent=2))
