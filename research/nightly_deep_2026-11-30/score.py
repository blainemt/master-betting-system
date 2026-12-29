import json,gzip,sys,collections,hashlib
from datetime import datetime
from pathlib import Path
import numpy as np
from scipy.special import expit,logit
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
P=json.loads((R/'data/engine/alt_ladder_v1.json').read_text());d=json.load(gzip.open(O/'paper_nov29_grades.json.gz','rt')); parse=lambda s:datetime.fromisoformat(s.replace('Z','+00:00'));rng=np.random.default_rng(20261130)
def score(rows,pkey,base='ask'):
 if not rows:return None
 y=np.array([r['y'] for r in rows]);p=np.array([r[pkey] for r in rows]);a=np.array([r[base] for r in rows]);pc=np.clip(p,.001,.999);ac=np.clip(a,.001,.999);delta=np.column_stack(((p-y)**2-(a-y)**2,-y*np.log(pc/ac)-(1-y)*np.log((1-pc)/(1-ac))))
 groups=sorted({r['game'] for r in rows});z=np.array([[sum(1 for r in rows if r['game']==g),*delta[[r['game']==g for r in rows]].sum(axis=0)] for g in groups]);tot=z.sum(axis=0);ci=None
 if len(z)>1:
  zz=z[rng.integers(0,len(z),(10000,len(z)))].sum(axis=1);ci=np.quantile(zz[:,1:]/zz[:,0,None],[.025,.975],axis=0).T.tolist()
 return {'n':len(rows),'games':len(groups),'dates':1,'brier':float(tot[1]/tot[0]),'logloss':float(tot[2]/tot[0]),'game_ci95':ci,'date_ci95':None}
rows=[]
for x in d['graded']:
 m=d['markets'][x['ticker']];p=x.get('model_p');a=x.get('ask')
 if x['league'] not in ('nba','nhl','nfl') or not isinstance(p,(int,float)) or not isinstance(a,(int,float)) or not (0<=p<=1 and 0<a<1):continue
 q=cal_prob(p,a,x['league'],x['market'],P)
 if q is None:continue
 rows.append(dict(x,y=int(x['grade']=='win'),prob=q,settlement_ts=m.get('settlement_ts')))
best={}
for x in rows:
 if x['ticker'] not in best or x['model_p']>best[x['ticker']]['model_p']:best[x['ticker']]=x
selected=list(best.values());grading={}
for s,m in sorted({(r['league'],r['market']) for r in selected}):grading[s+'|'+m]=score([r for r in selected if r['league']==s and r['market']==m],'prob')
# Both rule sets' frozen criteria, exact side rather than ticker-selected. Capture freezes the pair, not a new underlying model issuance.
sets={}
for ver,t in [('v1','2026-11-29T01:00:08-08:00'),('v2','2026-11-29T01:03:14-08:00')]:
 T=parse(t); eligible=[];ex=collections.Counter();seen=set()
 for x in rows:
  key=(x['ticker'],x['side']);start=x.get('start_utc');fetch=x.get('source_fetched_at');settle=x.get('settlement_ts')
  if not(start and fetch and settle):ex['missing_timestamp']+=1;continue
  if not(T<parse(d['candidate_frozen_at_pt'])<parse(start) and T<parse(fetch)<parse(start) and parse(settle)>T and parse(start)>T):ex['outside_timing']+=1;continue
  if key in seen:ex['duplicate_side']+=1;continue
  seen.add(key);eligible.append(x)
 f=json.loads((R/f'research/nightly_deep_2026-11-29/frozen_refits{ "_v2" if ver=="v2" else ""}.json').read_text())['fits'];out={}
 for key in ('nba|SPREAD','nba|TOTAL','nhl|SPREAD','nhl|TOTAL','nba|high_prop','nfl|high_prop'):
  s,cat=key.split('|');rr=[]
  for x in eligible:
   if x['league']!=s:continue
   if cat=='high_prop':
    if not x['market'].startswith('PROP') or not (x['model_p']>=.95 if s=='nba' else .8<=x['model_p']<.9):continue
    fit=f[key];q=float(expit(fit['intercept']+fit['slope']*logit(np.clip(x['ask'],.001,.999))))
   else:
    if not x['market'].startswith('GAME') or cat not in x['market'].upper():continue
    pp=x['ask'] if x['model_p']>=.95 else x['model_p'];q=x['ask']+f[key]['w']*(pp-x['ask'])
   rr.append(dict(x,candidate=q))
  out[key]={'candidate_minus_production':score(rr,'candidate','prob'),'candidate_minus_ask':score(rr,'candidate'),'production_minus_ask':score(rr,'prob'),'gate':'FAIL: at most one date; requires >=30 dates and >=100 games; unavailable tests p=1 in Holm family'}
 sets[ver]={'freeze_pt':t,'eligible_sides':len(eligible),'excluded':dict(ex),'cells':out}
post={}
for s,m in sorted({(r['league'],r['market']) for r in selected}):
 rr=[r for r in selected if r['league']==s and r['market']==m];post[s+'|'+m]=score(rr,'prob')
out={'grading_ticker_selected':grading,'postprereg_all_sides':sets,'captured_utc':d['captured_utc'],'settlement_counts':d['counts'],'selected_count':len(selected),'candidate_sha256':d['candidate_sha256'],'config_sha256':hashlib.sha256((R/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest(),'method':'Game bootstrap 10000; seed 20261130; date CI unavailable on one date. Current cal_prob replay on saved model and recorded ask, not proof issued by this mapping. Underlying forecast generated before freeze but pair observed afterwards.'}
(O/'score_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
