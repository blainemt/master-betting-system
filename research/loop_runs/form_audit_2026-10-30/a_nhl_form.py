"""Wave A offline audit. All databases read-only; writes only this research folder."""
import sys,json,math,sqlite3,glob,bisect
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from scripts.model_reliability import model_source
OUT=Path(__file__).parent; PT=ZoneInfo('America/Los_Angeles'); REPS=5000

def pt(s):
 try:return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).date().isoformat()
 except:return ''
def conn(p):
 c=sqlite3.connect(f'file:{ROOT/p}?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def boxes():
 games={};stats={}
 for p in sorted((ROOT/'data/raw/nhl_v2/complete_stats').glob('*timeonice*.json')):
  for r in json.loads(p.read_text()).get('data',[]):stats[(str(r['gameId']),str(r['playerId']))]=r
 for pattern in ['data/raw/nhl_box/*.json','data/raw/nhl_v2/box/*.json','research/postmortems/final_2026-10-29_work/boxes/nhl_*.json']:
  for p in sorted(ROOT.glob(pattern)):
   d=json.loads(p.read_text())
   if d.get('playerByGameStats') and d.get('gameState') in ('OFF','FINAL') and d.get('gameDate'):games[str(d['id'])]=d
 by=defaultdict(list); names=defaultdict(set); eventmap={}
 for gid,d in sorted(games.items(),key=lambda x:(x[1]['gameDate'],x[0])):
  for side,other in [('awayTeam','homeTeam'),('homeTeam','awayTeam')]:
   for grp in ['forwards','defense']:
    for p in d['playerByGameStats'][side].get(grp,[]):
     try:m,s=map(int,p.get('toi','0:00').split(':'));toi=m+s/60
     except:continue
     if toi<=0:continue
     pid=str(p['playerId']); n=p['name']['default']; names[norm_name(n)].add(pid)
     by[pid].append(dict(gid=gid,date=d['gameDate'],start=d.get('startTimeUTC'),team=d[side]['abbrev'],points=p.get('goals',0)+p.get('assists',0),toi=toi,pp=stats.get((gid,pid),{}).get('ppTimeOnIce',0)/60,pp_known=(gid,pid) in stats))
 try:
  full=json.loads((ROOT/'data/raw/nhl_names.json').read_text())
  for pid,n in full.items():names[norm_name(n)].add(str(pid))
 except:pass
 return by,names,games

def metrics(df,col):
 if len(df)==0:return dict(n=0,games=0,dates=0,brier=None,logloss=None,hit=None,ece=None,reliability=[])
 p=np.clip(df[col].to_numpy(float),1e-8,1-1e-8); y=df.y.to_numpy(float);bins=[]
 for i in range(10):
  z=(p>=i/10)&(p<(i+1)/10);bins.append(dict(lo=i/10,hi=(i+1)/10,n=int(z.sum()),pred=float(p[z].mean()) if z.any() else None,hit=float(y[z].mean()) if z.any() else None))
 return dict(n=len(df),games=df.event_id.nunique(),dates=df.date.nunique(),brier=float(np.mean((p-y)**2)),logloss=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),hit=float(y.mean()),mean_model=float(p.mean()),ece=sum(b['n']*abs(b['pred']-b['hit']) for b in bins if b['n'])/len(df),reliability=bins)

def gains(df,col):
 if df.empty:return {}
 y=df.y.to_numpy(); a=np.clip(df.incumbent.to_numpy(),1e-8,1-1e-8);b=np.clip(df[col].to_numpy(),1e-8,1-1e-8)
 vals={'brier':(a-y)**2-(b-y)**2,'logloss':(-y*np.log(a)-(1-y)*np.log1p(-a))-(-y*np.log(b)-(1-y)*np.log1p(-b))}
 g=df.event_id.to_numpy(); events=sorted(set(g));rng=np.random.default_rng(103001);idx=rng.integers(0,len(events),(REPS,len(events)))
 result={}
 for key,v in vals.items():
  sums=np.array([v[g==e].sum() for e in events]);counts=np.array([(g==e).sum() for e in events]);boot=sums[idx].sum(1)/counts[idx].sum(1)
  result[key]=dict(gain=float(v.mean()),ci95=list(map(float,np.quantile(boot,[.025,.975]))) if len(events)>1 else None)
 return result

def selection(df,keep,col='incumbent'):
 result={};events=sorted(df.event_id.unique());rng=np.random.default_rng(103001);idx=rng.integers(0,len(events),(REPS,len(events))) if events else None
 for N in [5,10,20]:
  before=df.sort_values(['date','incumbent','event_id','player'],ascending=[True,False,True,True]).groupby('date').head(N)
  after=df[keep].sort_values(['date',col,'event_id','player'],ascending=[True,False,True,True]).groupby('date').head(N)
  rec=dict(before=metrics(before,'incumbent'),after=metrics(after,col),hit_delta=None,ci95=None)
  if len(before) and len(after):
   rec['hit_delta']=float(after.y.mean()-before.y.mean());s=[];n=[]
   for d in [before,after]:
    s.append(np.array([d.loc[d.event_id==e,'y'].sum() for e in events]));n.append(np.array([(d.event_id==e).sum() for e in events]))
   den0=n[0][idx].sum(1);den1=n[1][idx].sum(1);ok=(den0>0)&(den1>0);bs=s[1][idx].sum(1)[ok]/den1[ok]-s[0][idx].sum(1)[ok]/den0[ok]
   if len(events)>1 and len(bs):rec['ci95']=list(map(float,np.quantile(bs,[.025,.975])))
  result[str(N)]=rec
 return result

def main():
 by,names,games=boxes(); c=conn(Path('data/master.db')); raw=[]; snapshot_mantha=[];inventory={}
 events={r['event_id']:dict(r) for r in c.execute('select * from events')}
 # All saved NHL points under line .5, not just Dabble displays.
 for rr in c.execute("select * from pick_log where league='nhl' and market like '%player_points' and selection='under' and line=.5 order by shown_at,id"):
  r=dict(rr);r.update(source='pick_log',capture=r['shown_at'],incumbent=r['model_prob'],start=r.get('start_utc') or events.get(r['event_id'],{}).get('start_utc'));raw.append(r)
 for rr in c.execute("select * from forecasts where league='nhl' and market='player_points' and line=.5 order by locked_at,id"):
  r=dict(rr);r.update(source='forecasts',capture=r['locked_at'],incumbent=None if r['prob'] is None else 1-r['prob'],start=r['start_utc'],result='win' if r['y']==0 else 'loss' if r['y']==1 else None,selection='under',market='PROP:player_points',model_version=r['model'],market_nv=None if r['nv_prob'] is None else 1-r['nv_prob']);raw.append(r)
 for rr in c.execute("select * from list_snapshots where tag like '%nhl%' or tag='list:unders'"):
  ss=dict(rr); grades={r['idx']:dict(r) for r in c.execute('select * from list_grades where snapshot_id=?',(ss['id'],))}
  for i,r in enumerate(json.loads(ss['rows_json'])):
   if 'mantha' in str(r.get('player','')).lower() and ss['list_date']=='2026-10-30':snapshot_mantha.append(dict(snapshot_id=ss['id'],tag=ss['tag'],created_at=ss['created_at'],row=r))
   if r.get('league')!='nhl' or not str(r.get('market','')).endswith('player_points') or r.get('selection')!='under' or r.get('line')!=.5:continue
   g=grades.get(i,{});r=dict(r,source='list_snapshots',capture=r.get('shown_at') or r.get('frozen_at') or ss['created_at'],incumbent=r.get('model_prob',r.get('hit_prob')),start=r.get('start_utc'),result=g.get('result'),graded_at=g.get('graded_at'));raw.append(r)
 counts=Counter(); unique={}; disagreements=[]
 for r in sorted(raw,key=lambda r:r.get('capture') or ''):
  start=r.get('start');capture=r.get('capture');p=r.get('incumbent');key=(str(r.get('event_id')),norm_name(r.get('player','')),r.get('line'))
  if r['source']=='pick_log' and not model_source(r):counts['non_model_source']+=1;continue
  if r['source']=='list_snapshots' and r.get('prob_source') not in (None,'model'):counts['non_model_source']+=1;continue
  if not start or not capture or capture>=start:counts['not_verified_pregame']+=1;continue
  if 'placed_in_game' in str(r.get('flags','')):counts['in_game']+=1;continue
  # Preserve grade on earliest nonnull probability; terminal grade may be attached from later capture.
  if key not in unique:unique[key]=r
  else:
   old=unique[key]
   if old.get('incumbent') is None and p is not None:
    if old.get('result') in ('win','loss') and r.get('result') not in ('win','loss'):r=dict(r,result=old['result'],actual=old.get('actual'),graded_at=old.get('graded_at'))
    unique[key]=r;old=r
   if r.get('result') in ('win','loss') and old.get('result') not in ('win','loss'):old.update(result=r['result'],actual=r.get('actual'),graded_at=r.get('graded_at'))
   if p is not None and old.get('incumbent') is not None and abs(p-old['incumbent'])>1e-6:disagreements.append(dict(key=key,first=old['incumbent'],later=p,source=r['source']))
 rows=[]
 for r in unique.values():
  if r.get('result') not in ('win','loss'):counts['ungraded']+=1;continue
  if r.get('incumbent') is None:counts['missing_model']+=1;continue
  pids=names.get(norm_name(r['player']),set())
  if len(pids)!=1:counts['unmatched_or_ambiguous_name']+=1;continue
  pid=next(iter(pids));day=pt(r['start']);cut=min(day,pt(r['capture']));h=[x for x in by[pid] if x['date']<cut]
  if len(h)<5:counts['less_than_5_histories']+=1;continue
  season=str(int(day[:4])-(int(day[5:7])<7));s=[x for x in h if x['gid'][:4]==season];prior=[x for x in h if x['gid'][:4]==str(int(season)-1)]
  r0=sum(x['points'] for x in prior)/max(sum(x['toi'] for x in prior),1) if prior else .45/14
  rate=lambda v,p:(sum(x['points'] for x in v)+150*p)/(sum(x['toi'] for x in v)+150)
  rs=rate(s,r0);r5=rate(h[-5:],rs);r10=rate(h[-10:],rs);pp5=np.mean([x['pp'] for x in h[-5:]]);pp10=np.mean([x['pp'] for x in h[-10:]])
  mu=(.5*rs+.3*r10+.2*r5)*np.mean([x['toi'] for x in h[-5:]])*np.clip((pp5+1)/(pp10+1),.8,1.2)
  rows.append(dict(player=r['player'],pid=pid,event_id=str(r['event_id']),date=day,capture=r['capture'],source=r['source'],incumbent=float(r['incumbent']),y=int(r['result']=='win'),graded_at=r.get('graded_at'),nv=r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob'),form=float(math.exp(-mu)),mu=float(mu),l5_hit=sum(x['points']>0 for x in h[-5:]),l5_points=sum(x['points'] for x in h[-5:]),l10_points=sum(x['points'] for x in h[-10:]),toi5=float(np.mean([x['toi'] for x in h[-5:]])),pp5=float(pp5),pp_known5=sum(x['pp_known'] for x in h[-5:]),asof=h[-1]['date'],version=r.get('model_version'),feature_cut=cut))
 df=pd.DataFrame(rows).sort_values(['date','capture']);weights=[];folds=[]
 for day in sorted(df.date.unique()):
  cut=datetime.fromisoformat(day).replace(tzinfo=PT).astimezone(timezone.utc).isoformat();tr=df[(df.date<day)&df.graded_at.notna()&(df.graded_at<cut)]
  w=min([0,.25,.5],key=lambda w:np.mean(((1-w)*tr.incumbent+w*tr.form-tr.y)**2)) if len(tr)>=20 else 0
  df.loc[df.date==day,'adaptive']=(1-w)*df.loc[df.date==day,'incumbent']+w*df.loc[df.date==day,'form'];folds.append(dict(date=day,train_n=len(tr),train_max=tr.date.max() if len(tr) else None,weight=w))
 df['fixed25']=.75*df.incumbent+.25*df.form;df['book50']=.5*df.incumbent+.5*pd.to_numeric(df.nv,errors='coerce');df['gate_form']=df.l5_hit<3;df['gate70']=df.incumbent>=.70
 results=dict(protocol='A_PREREG.md',draws=REPS,seed=103001,raw_source_counts=dict(Counter(r['source'] for r in raw)),unique_contracts=len(unique),exclusions=dict(counts),disagreements=disagreements,folds=folds,box_games=len(games),box_player_games=sum(map(len,by.values())),cohorts={})
 for name,z in [('all_saved',df),('post_current_training_cutoff',df[df.date>'2026-10-19'])]:
  res=dict(before=metrics(z,'incumbent'),candidates={},buckets=[],per_date={})
  for col in ['adaptive','fixed25','book50']:
   a=z[z[col].notna()];aff=a[np.abs(a[col]-a.incumbent)>1e-12]
   res['candidates'][col]=dict(all_before=metrics(a,'incumbent'),after=metrics(a,col),gain=gains(a,col),affected_before=metrics(aff,'incumbent'),affected_after=metrics(aff,col),affected_gain=gains(aff,col),selection=selection(a,pd.Series(True,index=a.index),col))
  for col in ['gate_form','gate70']:
   a=z[z[col]];res['candidates'][col]=dict(retained=metrics(a,'incumbent'),removed=metrics(z[~z[col]],'incumbent'),gain_retained=gains(a,'incumbent'),selection=selection(z,z[col]))
  res['candidates']['exclude_all']=dict(retained=metrics(z.iloc[:0],'incumbent'),selection=selection(z,pd.Series(False,index=z.index)))
  for lo in np.arange(0,1,.1):
   a=z[(z.incumbent>=lo)&(z.incumbent<lo+.1)];res['buckets'].append(dict(lo=float(lo),**metrics(a,'incumbent')))
  for day,a in z.groupby('date'):res['per_date'][day]=dict(before=metrics(a,'incumbent'),adaptive=metrics(a,'adaptive'),gain=gains(a,'adaptive'))
  results['cohorts'][name]=res
 # Prior-season panels are research distributions; do not mislabel as incumbent.
 contracts=pd.read_pickle(ROOT/'data/projection_cache/nhl_contracts.pkl');scored=pd.read_pickle(ROOT/'data/projection_cache/nhl_points_scored.pkl');pred=pd.read_pickle(ROOT/'data/projection_cache/nhl_points_predictions.pkl')
 results['historical_coverage']=dict(contracts=len(contracts),point_half_contracts=int(((contracts.market=='player_points')&(contracts.line==.5)).sum()),scored_research=len(scored),scored_research_point_half=int((scored.line==.5).sum()),prediction_player_games=len(pred),reason_not_incumbent='projection_v4 research distributions differ from live v3; saved current model cannot be backcast over its training labels')
 results['mantha']=dict(saved_snapshots=snapshot_mantha,history=by.get('8477511',[])[-15:],today_final=[dict(gid=gid,state=d['gameState'],date=d['gameDate'],players=[dict(p,team=d[side]['abbrev']) for side in ['awayTeam','homeTeam'] for grp in ['forwards','defense'] for p in d['playerByGameStats'][side].get(grp,[]) if str(p['playerId'])=='8477511']) for gid,d in games.items() if d['gameDate']=='2026-10-30' and any(str(p['playerId'])=='8477511' for side in ['awayTeam','homeTeam'] for grp in ['forwards','defense'] for p in d['playerByGameStats'][side].get(grp,[]))])
 df.to_json(OUT/'A_predictions.json',orient='records',indent=2);(OUT/'A_results.json').write_text(json.dumps(results,indent=2,default=str,allow_nan=False)+'\n')
 print(json.dumps({k:results[k] for k in ['raw_source_counts','unique_contracts','exclusions','historical_coverage']},indent=2));print('Rows',len(df),'games',df.event_id.nunique(),'dates',df.date.nunique());print(df.groupby('date').size())
if __name__=='__main__':main()
