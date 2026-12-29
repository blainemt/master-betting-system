"""F1 read-only chronological Honest audit; see F1_PROTOCOL.md before interpreting."""
import sys, json, sqlite3, importlib.util
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import defaultdict, Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from scripts import best20, fit_cal_blend
from scripts.model_reliability import model_source
OUT=Path(__file__).parent
PT=ZoneInfo('America/Los_Angeles')
DRAW=5000
SEED=102901

def date(st): return datetime.fromisoformat(st).astimezone(PT).date().isoformat()
def key(r): return (r.get('league'),r.get('event_id'),r.get('player') or '',r.get('market'),r.get('selection'),r.get('line'))
def valid(p): return isinstance(p,(float,int)) and 0<p<1

def load():
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 picks=[dict(r) for r in c.execute('select p.*,coalesce(p.start_utc,e.start_utc) st from pick_log p left join events e using(event_id) order by p.shown_at,p.id')]
 snaps=[dict(r) for r in c.execute("select * from list_snapshots where tag like 'list:%' and version=1 order by list_date,tag")]
 have={(s['tag'],s['list_date']) for s in snaps if '"market_source"' in s['rows_json']}
 for v in c.execute("select * from list_snapshots where (tag like 'list:top50_props:%' or tag like 'list:top100_all:%') and version>1 and rows_json like '%\"market_source\"%' order by list_date,tag,version"):
  if (v['tag'],v['list_date']) not in have: have.add((v['tag'],v['list_date']));snaps.append(dict(v))
 grades=defaultdict(dict)
 for g in c.execute('select * from list_grades'): grades[g['snapshot_id']][g['idx']]=dict(g)
 lists=[]
 for s in sorted(snaps,key=lambda s:s['created_at']):
  for i,v in enumerate(json.loads(s['rows_json'])):
   g=grades[s['id']].get(i,{})
   lists.append(dict(v,id=f"list:{s['id']}:{i}",st=v.get('start_utc'),shown_at=v.get('frozen_at') or v.get('shown_at') or s['created_at'],result=g.get('result'),graded_at=g.get('graded_at'),_source='list'))
 history=[]; seen=set()
 for r in picks+lists:
  if not r.get('st') or not r.get('shown_at') or r['shown_at']>=r['st'] or 'placed_in_game' in (r.get('flags') or ''):continue
  p=r.get('hit_prob') if r.get('_source')=='list' else r.get('model_prob')
  if not valid(p) or r.get('result') not in ('win','loss') or r.get('selection') not in ('under','over'):continue
  k=key(r)
  if k in seen:continue
  seen.add(k)
  history.append(dict(r,p=p,y=int(r['result']=='win'),slate=date(r['st'])))
 # Exact same-contract grades can be carried back to its first saved pregame forecast.
 outcomes={};conflicts=set()
 for r in picks+lists:
  if r.get('result') in ('win','loss'):
   k=key(r)
   if k in outcomes and outcomes[k][0]!=r['result']:conflicts.add(k)
   if k not in outcomes or (r.get('graded_at') or '9999')<(outcomes[k][1] or '9999'):outcomes[k]=(r['result'],r.get('graded_at'))
 rows={}; audit=Counter()
 for r in sorted(picks+lists,key=lambda v:(v.get('shown_at') or '9999',str(v['id']))):
  if r.get('venue')!='Dabble' or not str(r.get('market')).startswith('PROP:') or r.get('selection') not in ('under','over'):continue
  if not r.get('st') or not r.get('shown_at') or r['shown_at']>=r['st'] or 'placed_in_game' in (r.get('flags') or ''):continue
  if date(r['st'])>='2026-10-29':audit['excluded_unfinished_or_future']+=1;continue
  if not valid(r.get('model_prob')) or not model_source(r):audit['missing_or_nonmodel']+=1;continue
  k=key(r)
  if k in rows:continue
  if k in conflicts:audit['conflicting_grade_contracts']+=1;continue
  if k not in outcomes:continue
  result,graded=outcomes[k];nv=r.get('market_nv');m=nv if valid(nv) else r.get('fair_prob')
  rows[k]=dict(id=r['id'],source=r.get('_source','pick_log'),league=r['league'],event=f"{r['league']}:{r['event_id']}",event_id=r['event_id'],player=r['player'],market=r['market'].removeprefix('PROP:'),side=r['selection'],line=r['line'],p=r['model_prob'],nv=nv if valid(nv) else None,m=m if valid(m) else None,y=int(result=='win'),graded=graded,shown=r['shown_at'],slate=date(r['st']),saved_cal=r.get('cal_p'),flags=r.get('flags'),n_books=r.get('n_books'),injury=r.get('injury_status'))
 # Forecasts have no venue or saved side and cannot be declared Dabble selections.
 audit['forecast_graded_rows']=c.execute("select count(*) from forecasts where y is not null and locked_at<start_utc").fetchone()[0]
 audit['official_snapshot_rows']=len(lists);audit['history_rows']=len(history)
 c.close()
 return list(rows.values()),history,dict(audit)

def timely(r,h,cutoff,grade='graded'):return r['slate']<h and r.get(grade) and datetime.fromisoformat(r[grade])<datetime.fromisoformat(cutoff)
def table(hist,h,cutoff):
 return best20.cohort_table((r['league'],best20.stat_of(r['market']),r['selection'],r.get('venue') or '?',r['p'],r['y']) for r in hist if timely(r,h,cutoff,'graded_at'))
def ci(v,g):
 v=np.asarray(v,float)
 if v.ndim==1:v=v[:,None]
 u,inv=np.unique(np.asarray(g,str),return_inverse=True)
 if len(u)<2:return None
 sums=np.array([v[inv==i].sum(0) for i in range(len(u))]);ns=np.bincount(inv)
 ix=np.random.default_rng(SEED).integers(0,len(u),(DRAW,len(u)))
 draws=sums[ix].sum(1)/ns[ix].sum(1)[:,None]
 return np.quantile(draws,[.025,.975],axis=0).T.tolist()
def losses(p,y):
 p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
 return np.column_stack(((p-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)))
def score(rs,name):
 if not rs:return {'n':0,'games':0}
 y=np.array([r['y'] for r in rs]);p=np.array([r[name] for r in rs]);b=np.array([r['honest'] for r in rs]);g=[r['event'] for r in rs]
 loss=losses(p,y);bl=losses(b,y)
 return dict(n=len(rs),games=len(set(g)),hit=float(y.mean()),stated=float(p.mean()),baseline_stated=float(b.mean()),loss=loss.mean(0).tolist(),baseline_loss=bl.mean(0).tolist(),gain=(bl-loss).mean(0).tolist(),gain_ci95=ci(bl-loss,g),hit_ci95=ci(y,g),reliability_ci95=ci(y-p,g))
def scope(r,s):return s=='all' or r['side']=='under' and r['p']-r['nv']>=(.08 if s=='under8' else .15)-1e-12

def apply_candidates(rs,prior):
 params={}
 for s in ['all','under8','under15']:
  tr=[r for r in prior if r['nv'] is not None and scope(r,s)]
  x=np.array([r['honest']-r['nv'] for r in tr]);z=np.array([r['y']-r['nv'] for r in tr]);den=x@x
  a=float(np.clip(x@z/den,0,1)) if den>0 else 1.
  params['fit_'+s]=dict(alpha=a,train_n=len(tr),max_date=max((r['slate'] for r in tr),default=None))
  for r in rs:
   for typ,w in [('half',.5),('fit',a)]:r[typ+'_'+s]=w*r['honest']+(1-w)*r['nv'] if scope(r,s) else r['honest']
 for G in [.08,.15]:
  name=f'cap{int(G*100)}';tr=[r for r in prior if r['nv'] is not None and r['side']=='under' and r['p']-r['nv']>=G-1e-12]
  # Grid is fixed before evaluation; parameter selected only using earlier rows.
  grid=np.linspace(0,1,101)
  err=[sum((min(r['honest'],r['nv']+v*(r['p']-r['nv']))-r['y'])**2 for r in tr) for v in grid]
  coef=float(grid[int(np.argmin(err))]) if tr else 1.
  params[name]=dict(c=coef,train_n=len(tr),max_date=max((r['slate'] for r in tr),default=None))
  for r in rs:r[name]=min(r['honest'],r['nv']+coef*(r['p']-r['nv'])) if r['side']=='under' and r['p']-r['nv']>=G-1e-12 else r['honest']
 bad=set()
 groups=defaultdict(list)
 for r in prior:groups[(r['league'],r['market'],r['side'])].append(r)
 for k,v in groups.items():
  if len(v)>=25 and np.mean([r['y']-r['honest'] for r in v])<-.05:bad.add(k)
 for r in rs:
  for name in ['book_agree','diversify','min65','drop_bad']:r[name]=r['honest']
  r['drop_cohort']=(r['league'],r['market'],r['side']) in bad
 params['drop_bad']=[list(k) for k in sorted(bad)]
 return params

def select(rs,name,n=20,less=False):
 cand=[r for r in rs if r[name]>= (.65 if name=='min65' else .60) and (not less or r['side']=='under') and (name!='book_agree' or r['nv'] is not None and r['nv']>=.50) and (name!='drop_bad' or not r['drop_cohort'])]
 out=[];game=Counter();player=Counter();stat=Counter();seen=set()
 for r in sorted(cand,key=lambda r:(-r[name],-r['cal'],str(r['id']))):
  k=(r['event'],r['player'],r['market']);s=(r['league'],r['market'])
  if k in seen or game[r['event']]>=4 or player[r['player']]>=2 or name=='diversify' and stat[s]>=4:continue
  seen.add(k);game[r['event']]+=1;player[r['player']]+=1;stat[s]+=1;out.append(r)
  if len(out)==n:break
 return out

def selection_comparison(rs,name,n,less):
 # Compare fixed selected boards using paired whole-event ratio bootstraps.
 # Intervals condition on these rankings; they do not certify selection stability.
 dates=sorted({r['slate'] for r in rs});daily=[]
 for d in dates:
  z=[r for r in rs if r['slate']==d];a=select(z,name,n,less);b=select(z,'honest',len(a),less) if a else []
  daily.append(dict(date=d,n=len(a),incumbent_n=len(b),hit=float(np.mean([r['y'] for r in a])) if a else None,incumbent_hit=float(np.mean([r['y'] for r in b])) if b else None,ids=[r['id'] for r in a],incumbent_ids=[r['id'] for r in b]))
 # Fixed selected boards, paired event-weighted ratio bootstrap; reports uncertainty
 # conditional on selection, no claims that 2 slates identify selection stability.
 a=[r for d in dates for r in select([v for v in rs if v['slate']==d],name,n,less)]
 b=[r for d in dates for r in select([v for v in rs if v['slate']==d],'honest',len(select([v for v in rs if v['slate']==d],name,n,less)),less) if select([v for v in rs if v['slate']==d],name,n,less)]
 if not a or not b:return dict(daily=daily,n=len(a),gain_ci95=None)
 games=sorted({r['event'] for r in a+b});ix={g:i for i,g in enumerate(games)}
 sums=np.zeros((len(games),8))
 for j,z in [(0,a),(2,b)]:
  for r in z:
   sums[ix[r['event']],j]+=r['y'];sums[ix[r['event']],j+1]+=1
   sums[ix[r['event']],4+j:6+j]+=losses([r[name if j==0 else 'honest']],[r['y']])[0]
 draws=sums[np.random.default_rng(SEED).integers(0,len(games),(DRAW,len(games)))].sum(1)
 good=(draws[:,1]>0)&(draws[:,3]>0);g=draws[good,0]/draws[good,1]-draws[good,2]/draws[good,3]
 loss_gain=draws[good,6:8]/draws[good,3,None]-draws[good,4:6]/draws[good,1,None]
 actual_gain=losses([r['honest'] for r in b],[r['y'] for r in b]).mean(0)-losses([r[name] for r in a],[r['y'] for r in a]).mean(0)
 return dict(selected_loss_gain=actual_gain.tolist(),selected_loss_gain_ci95=np.quantile(loss_gain,[.025,.975],axis=0).T.tolist(),daily=daily,n=len(a),incumbent_n=len(b),hit=sum(r['y'] for r in a)/len(a),incumbent_hit=sum(r['y'] for r in b)/len(b),hit_gain=sum(r['y'] for r in a)/len(a)-sum(r['y'] for r in b)/len(b),gain_ci95=np.quantile(g,[.025,.975]).tolist(),games=len(games),ci='paired whole-game bootstrap of fixed selected boards; conditional on ranking; few dates')

def main():
 rows,hist,audit=load()
 spec=importlib.util.spec_from_file_location('f1x3',ROOT/'research/loop_runs/wave30_2026-10-29/x3_recalibrate.py');x3=importlib.util.module_from_spec(spec);spec.loader.exec_module(x3)
 calrows=[r for r in x3.load() if r['slate']<'2026-10-29']
 folds=[];prior=[];pred=[];fullpred=[];allpred=[]
 for h in sorted({r['slate'] for r in rows}):
  allte=[dict(r) for r in rows if r['slate']==h];cutoff=min(r['shown'] for r in allte)
  tr=[r for r in calrows if timely(r,h,cutoff)];P=fit_cal_blend.fit(tr);tab=table(hist,h,cutoff)
  for r in allte:
   r['cal']=fit_cal_blend.apply(P,r)
   if abs(r['cal']-r['p'])<1e-12 and r['m'] is not None:r['cal']=(r['p']+r['m'])/2
   r['honest'],r['cohort']=best20.honest(tab,r['league'],best20.stat_of('PROP:'+r['market']),r['side'],'Dabble',r['p'],r['cal'])
  te=[r for r in allte if r['nv'] is not None]
  earlier=[r for r in prior if timely(r,h,cutoff)]
  pars=apply_candidates(te,earlier)
  folds.append(dict(date=h,cutoff=cutoff,calibration_train_n=len(tr),all_dabble_n=len(allte),explicit_nv_n=len(te),seed=not bool(tr),params=pars))
  if tr:
   pred.extend(te)
   allpred.extend(allte)
   for r in allte:
    if r['nv'] is None:
     for name in ['half_all','half_under8','half_under15','fit_all','fit_under8','fit_under15','cap8','cap15','book_agree','diversify','min65','drop_bad']:r[name]=r['honest']
     r['drop_cohort']=(r['league'],r['market'],r['side']) in {tuple(k) for k in pars['drop_bad']}
   fullpred.extend(r for r in allte if r['m'] is not None)
  prior.extend(allte)
 names=['half_'+s for s in ['all','under8','under15']]+['fit_'+s for s in ['all','under8','under15']]+['cap8','cap15','book_agree','diversify','min65','drop_bad']
 tables={};reliability={};selections={}
 for name in names:
  s=name.split('_',1)[1] if name.startswith(('half_','fit_')) else 'under8' if name=='cap8' else 'under15' if name=='cap15' else 'all'
  for d in ['pooled']+sorted({r['slate'] for r in pred}):
   z=[r for r in pred if (d=='pooled' or r['slate']==d) and scope(r,s)]
   tables[name+'|'+d]=score(z,name)
  reliability[name]={f'{lo:.0%}-{hi:.0%}':score([r for r in pred if lo<=r[name]<hi and scope(r,s)],name) for lo,hi in [(.6,.7),(.7,.8),(.8,.9)]}
  selections[name]={str(n)+('_less' if less else '_best'):selection_comparison(pred,name,n,less) for n,less in [(20,False),(14,True),(20,True)]}
 reliability['honest']={f'{lo:.0%}-{hi:.0%}':score([r for r in pred if lo<=r['honest']<hi],'honest') for lo,hi in [(.6,.7),(.7,.8),(.8,.9)]}
 fullselections={name:{str(n)+('_less' if less else '_best'):selection_comparison(fullpred,name,n,less) for n,less in [(20,False),(14,True),(20,True)]} for name in names}
 fullbaseline={d:score([r for r in fullpred if d=='pooled' or r['slate']==d],'honest') for d in ['pooled']+sorted({r['slate'] for r in fullpred})}
 allbaseline={d:score([r for r in allpred if d=='pooled' or r['slate']==d],'honest') for d in ['pooled']+sorted({r['slate'] for r in allpred})}
 allreliability={f'{lo:.0%}-{hi:.0%}':score([r for r in allpred if lo<=r['honest']<hi],'honest') for lo,hi in [(.6,.7),(.7,.8),(.8,.9)]}
 result=dict(all_graded_dabble_baseline=allbaseline,all_graded_reliability=allreliability,full_dabble_baseline=fullbaseline,full_pool_selections=fullselections,protocol='F1_PROTOCOL.md',bootstrap_draws=DRAW,seed=SEED,audit=audit,folds=folds,n=len(pred),games=len({r['event'] for r in pred}),tables=tables,reliability=reliability,selections=selections,limitations=['Snapshots DB contains no Dabble grades; odds_hist has book lines, not live-model forecasts.','Forecasts have no Dabble venue or saved selection; supplementary model diagnostics only, not eligible Dabble candidates.','Explicit-NV cohort replay cannot reproduce historical full live board/injury availability. No retrospective book imputation.','Prior waves already rejected NHL line/TOI/PP/opponent model refits; no provenance-complete new frozen exposure/rate/shape context to isolate a new feature.'])
 (OUT/'F1_results.json').write_text(json.dumps(result,indent=2)+'\n');(OUT/'F1_predictions.json').write_text(json.dumps(pred,indent=1)+'\n')
 for name in names:print(name,json.dumps(tables[name+'|pooled']),json.dumps(selections[name]['20_best']))
if __name__=='__main__':main()
