"""Preregistered extensions; no production writes, calls or DB mutations."""
import os,sys,json,copy,pickle
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
from pathlib import Path
import numpy as np,pandas as pd
from collections import defaultdict
from datetime import datetime,timezone
from a_nhl_form import ROOT,OUT,PT,boxes,conn,metrics,gains,selection,norm_name
sys.path[:0]=[str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nhl')]
import core
from v3_features import State
from p0 import Core,NFLCore
from engine import tail_runtime
from scripts import fit_cal_blend as fc
from scripts.model_reliability import model_source

def summarize(df,col):
 a=df[df[col].notna()];aff=a[np.abs(a[col]-a.incumbent)>1e-12]
 return dict(before=metrics(a,'incumbent'),after=metrics(a,col),gain=gains(a,col),affected_before=metrics(aff,'incumbent'),affected_after=metrics(aff,col),affected_gain=gains(aff,col),selection=selection(a,pd.Series(True,index=a.index),col))

def cal_rows():
 c=conn(Path('data/master.db'));rows=[];seen=set()
 for rr in c.execute("select p.*,e.start_utc est from pick_log p join events e using(event_id) where p.league='nhl' and p.selection='under' and p.model_prob is not null and p.shown_at<e.start_utc order by p.shown_at,p.id"):
  r=dict(rr);key=(r['event_id'],norm_name(r['player'] or ''),r['market'],r['selection'],r['line'])
  if not model_source(r):continue
  if key in seen or 'placed_in_game' in str(r.get('flags','')):continue
  if r['result'] not in ('win','loss') or not r['graded_at']:continue
  seen.add(key);m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob']
  rows.append(dict(side='under',league='nhl',p=r['model_prob'],m=m if m is not None and 0<m<1 else None,y=int(r['result']=='win'),date=datetime.fromisoformat(r['est']).astimezone(PT).date().isoformat(),graded_at=r['graded_at']))
 return rows

def main():
 saved=pd.read_json(OUT/'A_predictions.json',convert_dates=False); original=saved.copy();result={};training=cal_rows();folds=[]
 # Actual top_lists tail adapter proxy for unsupported NHL points, frozen pre-Oct fit.
 for col in ['incumbent','adaptive','fixed25','book50']:
  saved['tail_'+col]=[tail_runtime.adjust('nhl','PROP:player_points','under',p,None if pd.isna(nv) else nv)['prob'] if pd.notna(p) else np.nan for p,nv in zip(saved[col],saved.nv)]
 tail=saved.copy();tail['incumbent']=tail.tail_incumbent
 result['top_lists_proxy_tail']={col:summarize(tail,'tail_'+col) for col in ['adaptive','fixed25','book50']}
 for day in sorted(saved.date.unique()):
  cutoff=datetime.fromisoformat(day).replace(tzinfo=PT).astimezone(timezone.utc).isoformat();tr=[r for r in training if r['date']<day and r['graded_at']<cutoff];par=fc.fit(tr);folds.append(dict(date=day,n=len(tr),train_max=max([r['date'] for r in tr],default=None),params=par))
  for i in saved.index[saved.date==day]:
   r=saved.loc[i];nv=None if pd.isna(r.nv) else r.nv
   for col in ['incumbent','adaptive','fixed25','book50']:
    if pd.notna(r[col]):saved.loc[i,'cal_'+col]=fc.apply(par,dict(side='under',league='nhl',p=r[col],m=nv))
 cal=saved.copy();cal['incumbent']=cal.cal_incumbent
 result['cal_blend_walkforward']={col:summarize(cal,'cal_'+col) for col in ['adaptive','fixed25','book50']};result['cal_blend_folds']=folds
 # Rebuild state only with prior native boxes. Do not run predict_daily or write daily outputs.
 gs,stats,summary=core.load(); state=State();fixed=State(); queries=defaultdict(list)
 for i,r in saved.iterrows():queries[r.feature_cut].append((i,r))
 queries['2026-10-30'].append(('mantha',dict(pid='8477511',player='Anthony Mantha',team='NJD',incumbent=.641)))
 m=pickle.load(open(ROOT/'models/v2/nhl/artifacts/p0/player_points.pkl','rb'));splits=[];by,names,gameboxes=boxes();missing=[];rows=[];today={}
 for day in sorted(set(queries)|set(d['gameDate'] for d in gs)):
  # queries before same-date state updates
  for i,rr in queries.get(day,[]):
   r=dict(rr);pid=int(r['pid']);h=state.ph[pid]
   if not h:continue
   if i=='mantha':team='NJD';opp='VGK';home=False
   else:
    # target game's team/opponent from public box identity, never its performance
    matches=[(gid,d) for gid,d in gameboxes.items() if any(str(p['playerId'])==str(pid) for side in ['homeTeam','awayTeam'] for grp in ['forwards','defense'] for p in d['playerByGameStats'][side].get(grp,[])) and d['gameDate']==r['date']]
    if not matches:continue
    _,d=matches[0];side=next(side for side in ['homeTeam','awayTeam'] if any(str(p['playerId'])==str(pid) for grp in ['forwards','defense'] for p in d['playerByGameStats'][side].get(grp,[])));other='awayTeam' if side=='homeTeam' else 'homeTeam';team=d[side]['abbrev'];opp=d[other]['abbrev'];home=side=='homeTeam'
   p=dict(playerId=pid,position='D' if any(x.get('defense',False) for x in []) else 'C')
   # Recover position from latest prior box, not target-game stats.
   for gd in reversed(gs):
    if gd['gameDate']>=day:continue
    hit=[(pl,grp) for si in ['homeTeam','awayTeam'] for grp in ['forwards','defense'] for pl in gd['playerByGameStats'][si].get(grp,[]) if pl['playerId']==pid]
    if hit:p['position']=hit[0][0].get('position','D' if hit[0][1]=='defense' else 'C');break
   season=str(int(day[:4])-(int(day[5:7])<7));f,asof=state.make(p,team,opp,day,season,home,goalie=None);ff,af=fixed.make(p,team,opp,day,season,home,goalie=None)
   assert asof<day and af<day and m.train_max_date<day
   mu=float(m.mean(pd.DataFrame([f]))[0]);mf=float(m.mean(pd.DataFrame([ff]))[0]);pb=m.dist.export(mu)['pmf'][0];pf=m.dist.export(mf)['pmf'][0]
   if i=='mantha':
    hh=by['8477511'];hh=[x for x in hh if x['date']<day];s=[x for x in hh if x['gid'][:4]==season];prior=[x for x in hh if x['gid'][:4]==str(int(season)-1)];r0=sum(x['points'] for x in prior)/sum(x['toi'] for x in prior) if prior else .45/14
    rate=lambda a,p:(sum(x['points'] for x in a)+150*p)/(sum(x['toi'] for x in a)+150)
    rs=rate(s,r0);r5=rate(hh[-5:],rs);r10=rate(hh[-10:],rs);tm=np.mean([x['toi'] for x in hh[-5:]]);pp5=np.mean([x['pp'] for x in hh[-5:]]);pp10=np.mean([x['pp'] for x in hh[-10:]]);form=np.exp(-(.5*rs+.3*r10+.2*r5)*tm*np.clip((pp5+1)/(pp10+1),.8,1.2))
    today=dict(original_features=f,fallback_features=ff,incumbent_replay_mu=mu,fallback_mu=mf,incumbent_replay_probability=pb,fallback_probability=pf,tail_incumbent=tail_runtime.adjust('nhl','player_points','under',pb)['prob'],tail_fallback=tail_runtime.adjust('nhl','player_points','under',pf)['prob'],form_probability=float(form),fixed25_from_reported_641=float(.75*.641+.25*form),adaptive50_from_reported_641=float(.5*.641+.5*form),recent5=hh[-5:],season_n=len(s),season_points=sum(x['points'] for x in s),rate_season=rs,rate_last5=r5,rate_last10=r10,toi5=float(tm),prior_rate=r0)
   else:rows.append(dict(r,replay=pb,fallback=pf,replay_mu=mu,fallback_mu=mf,fallback_tail=tail_runtime.adjust('nhl','player_points','under',pf)['prob'],replay_tail=tail_runtime.adjust('nhl','player_points','under',pb)['prob']))
  for d in [d for d in gs if d['gameDate']==day]:
   state.update(d,stats,summary);fixed.update(d,stats,summary)
   for side in ['awayTeam','homeTeam']:
    for grp in ['forwards','defense']:
     for p in d['playerByGameStats'][side].get(grp,[]):
      pid=p['playerId'];hh=fixed.ph.get(pid,[])
      if hh and hh[-1]['date']==day and (d['id'],pid) not in stats:
       rr=hh[-1];rr['es']=rr['toi'];rr['pp']=0.;rr['sh']=0.;missing.append(dict(gid=d['id'],pid=pid,date=day,toi=rr['toi']))
 x=pd.DataFrame(rows);x['fallback_on_saved']=np.clip(x.incumbent+x.fallback-x.replay,1e-6,1-1e-6)
 result['split_toi']=dict(missing_player_games=len(missing),missing_recent_player_games=sum(r['date']>'2026-10-19' for r in missing),mismatch_saved_vs_replay=dict(n=len(x),mean_absolute=float(abs(x.incumbent-x.replay).mean()),max_absolute=float(abs(x.incumbent-x.replay).max()),within_1e6=int((abs(x.incumbent-x.replay)<1e-6).sum())),candidate_vs_saved=summarize(x,'fallback'),same_formula_replay=None)
 # Native raw-pmf replay comparator isolates fallback; additional saved comparator above is explicitly not exact input equivalence.
 native=x.copy();native['incumbent']=native.replay;result['split_toi']['same_formula_replay']=summarize(native,'fallback');nt=x.copy();nt['incumbent']=nt.replay_tail;result['split_toi']['top_lists_tail_replay']=summarize(nt,'fallback_tail')
 exact=x[np.abs(x.incumbent-x.replay)<1e-6].copy();result['split_toi']['exact_saved_replay_subset']=summarize(exact,'fallback')
 exact_affected=exact[np.abs(exact.fallback-exact.replay)>1e-6].copy()
 result['split_toi']['exact_affected_only']=summarize(exact_affected,'fallback')
 xc=x.copy()
 for i,r in xc.iterrows():
  par=next(f['params'] for f in folds if f['date']==r.date);nv=None if pd.isna(r.nv) else r.nv
  xc.loc[i,'cal_fallback']=fc.apply(par,dict(side='under',league='nhl',p=r.fallback,m=nv))
 xc['incumbent']=xc.cal_incumbent;result['split_toi']['cal_blend_walkforward']=summarize(xc,'cal_fallback')
 result['mantha']=today
 saved.to_json(OUT/'A_extended_predictions.json',orient='records',indent=2);x.to_json(OUT/'A_split_toi_predictions.json',orient='records',indent=2)
 # Retained exact-line current-family OOF, not the research C1 benchmark.
 ct=pd.read_pickle(ROOT/'data/projection_cache/nhl_contracts.pkl');ct=ct[(ct.market=='player_points')&(ct.line==.5)].copy();ct['id']=ct.gid.astype(str)+':'+ct.pid.astype(str);ct['y']=(ct.actual==0).astype(int);past=[]
 for name,path in [('cv',ROOT/'models/v2/nhl/artifacts/p0/player_points_cv.npz'),('holdout',ROOT/'models/v2/nhl/artifacts/p0/player_points_v3_glm_holdout.npz')]:
  z=np.load(path,allow_pickle=True)
  # CV contains family-prefixed arrays; fixed .5 is p column1.
  pp=z['p'] if 'p' in z.files else z['v3_glm_p']
  ids=z['id'] if 'id' in z.files else None
  if ids is None:
   result['historical_cv_missing']='No retained ID array; no positional assumption';continue
  a=pd.DataFrame(dict(id=ids.astype(str),date=z['date'].astype(str),incumbent=1-pp[:,1]));a=a.merge(ct,on=['id','date'],validate='one_to_one');a['event_id']=a.event_id.astype(str);past.append((name,a))
 result['historical_retained']={}
 for name,a in past:
  histories=[]
  for r in a.itertuples():
   h=[v for v in by[str(r.pid)] if v['date']<r.date]
   if len(h)<5:continue
   season=str(int(r.date[:4])-(int(r.date[5:7])<7));s=[v for v in h if v['gid'][:4]==season];prior=[v for v in h if v['gid'][:4]==str(int(season)-1)];r0=sum(v['points'] for v in prior)/max(sum(v['toi'] for v in prior),1) if prior else .45/14
   rate=lambda v,p:(sum(x['points'] for x in v)+150*p)/(sum(x['toi'] for x in v)+150);rs=rate(s,r0);rate5=rate(h[-5:],rs);rate10=rate(h[-10:],rs)
   mu=(.5*rs+.3*rate10+.2*rate5)*np.mean([x['toi'] for x in h[-5:]])*np.clip((np.mean([x['pp'] for x in h[-5:]])+1)/(np.mean([x['pp'] for x in h[-10:]])+1),.8,1.2)
   histories.append(dict(r._asdict(),form=np.exp(-mu),fixed25=.75*r.incumbent+.25*np.exp(-mu),book50=.5*r.incumbent+.5*(1-r.market_p),gate_form=sum(x['points']>0 for x in h[-5:])<3,gate70=r.incumbent>=.7))
  b=pd.DataFrame(histories);result['historical_retained'][name]=dict(before=metrics(b,'incumbent'),fixed25=summarize(b,'fixed25'),book50=summarize(b,'book50'),gate_form=dict(retained=metrics(b[b.gate_form],'incumbent'),selection=selection(b,b.gate_form)),gate70=dict(retained=metrics(b[b.gate70],'incumbent'),selection=selection(b,b.gate70)))
  b.to_json(OUT/f'A_historical_{name}_predictions.json',orient='records',indent=2)
 (OUT/'A_extensions.json').write_text(json.dumps(result,indent=2,default=str,allow_nan=False)+'\n');print('complete',len(x),'split replay rows')
if __name__=='__main__':main()
