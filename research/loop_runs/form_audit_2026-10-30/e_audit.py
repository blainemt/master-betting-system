"""Wave E: read-only NHL exposure repair replay. No fetching or live writes."""
import os,sys,json,pickle,math,sqlite3
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
from zoneinfo import ZoneInfo
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent
sys.path[:0]=[str(ROOT),str(OUT),str(ROOT/'models/v2/market'),str(ROOT/'models/v2/nhl')]
import numpy as np
import pandas as pd
import core
from v3_features import State,complete_split
from models.harness import norm_name
from scripts.model_reliability import model_source
from a_nhl_form import metrics,gains,selection,boxes
import a_nhl_form as common
common.REPS=5000
PT=ZoneInfo('America/Los_Angeles')
# Use the preregistered common seed for every paired comparison.
# a_nhl_form functions are copied with the seed changed, without mutating A artifacts.
import inspect
for fn in (gains,selection):
 source=inspect.getsource(fn).replace('103001','103005')
 exec(source,globals())
REPS=5000

def pt(s):return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).date().isoformat()
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def dump(name,x):
 def clean(v):
  if isinstance(v,dict):return {k:clean(w) for k,w in v.items()}
  if isinstance(v,(list,tuple)):return [clean(w) for w in v]
  if isinstance(v,(float,np.floating)) and not math.isfinite(v):return None
  return v
 (OUT/name).write_text(json.dumps(clean(x),indent=1,allow_nan=False,default=str)+'\n')
def ro():
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def load_saved():
 c=ro();ev={str(r['event_id']):dict(r) for r in c.execute("select * from events where league='nhl'")};raw=[];excluded=Counter()
 for rr in c.execute("select * from pick_log where league='nhl' and market like 'PROP:%' and model_prob is not null order by shown_at,id"):
  r=dict(rr)
  if not model_source(r):excluded['non_model_source']+=1;continue
  r.update(source='pick_log',capture=r['shown_at'],incumbent=r['model_prob'],start=r.get('start_utc') or ev.get(str(r['event_id']),{}).get('start_utc'),side=r['selection'],market_nv=r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob'))
  raw.append(r)
 for rr in c.execute("select * from forecasts where league='nhl' and prob is not null order by locked_at,id"):
  r=dict(rr)
  # Forecast probability is over; under is its complement only on half lines.
  for side in ('over','under'):
   if side=='under' and r['line'] is not None and float(r['line']).is_integer():
    excluded['forecast_integer_under_missing_push_mass']+=1;continue
   actual=r['actual'];result=None
   if actual is not None and r['line'] is not None and actual!=r['line']:result='win' if (actual>r['line'])==(side=='over') else 'loss'
   elif actual is None and r['y'] in (0,1):result=('win' if r['y']==1 else 'loss') if side=='over' else ('win' if r['y']==0 else 'loss')
   raw.append(dict(r,source='forecasts',capture=r['locked_at'],start=r['start_utc'],incumbent=r['prob'] if side=='over' else 1-r['prob'],result=result,side=side,market_nv=r['nv_prob'] if side=='over' else None if r['nv_prob'] is None else 1-r['nv_prob']))
 for ss in c.execute("select * from list_snapshots where tag like '%nhl%' or tag='list:unders'"):
  grades={r['idx']:dict(r) for r in c.execute('select * from list_grades where snapshot_id=?',(ss['id'],))}
  for i,r in enumerate(json.loads(ss['rows_json'])):
   if r.get('league')!='nhl' or not r.get('player'):continue
   if r.get('prob_source') not in (None,'model'):continue
   g=grades.get(i,{})
   nv=r.get('market_nv')
   if nv is None and r.get('market_source')=='no-vig consensus':nv=r.get('market_prob')
   raw.append(dict(r,source='list_snapshots',capture=r.get('shown_at') or r.get('frozen_at') or ss['created_at'],incumbent=r.get('raw_model_prob') if r.get('raw_model_prob') is not None else r.get('model_prob',r.get('hit_prob')),start=r.get('start_utc'),result=g.get('result'),graded_at=g.get('graded_at'),side=r.get('selection'),market_nv=nv))
 # Final postmortem contains additional saved ladder contracts and final grades.
 # Read the derived board only; do not access or change original real bet files.
 board=ROOT/'research/postmortems/final_2026-10-29_work/board_graded.jsonl'
 for line in board.read_text().splitlines():
  r=json.loads(line)
  if r.get('sport')!='nhl' or not r.get('genuine_model',True) or not r.get('pregame_eligible',True):continue
  raw.append(dict(r,league='nhl',market='player_'+r['stat'],capture=r['first_capture'],source='postmortem_final_board',incumbent=r['model_prob'],start=r['start_utc'],market_nv=r.get('book_nv')))
 c.close();unique={};sources=Counter(r['source'] for r in raw)
 for r in sorted(raw,key=lambda r:r.get('capture') or ''):
  if not r.get('start') or not r.get('capture') or dt(r['capture'])>=dt(r['start']):excluded['not_pregame']+=1;continue
  if pt(r['start'])>'2026-10-29':excluded['unfinished_or_outside_cutoff']+=1;continue
  if 'placed_in_game' in str(r.get('flags','')):excluded['in_game_flag']+=1;continue
  if r.get('incumbent') is None or r.get('line') is None or r.get('side') not in ('over','under'):excluded['invalid_contract']+=1;continue
  r['stat']=r['market'].removeprefix('PROP:').removeprefix('player_')
  key=(str(r.get('event_id')),norm_name(r['player']),r['stat'],r['side'],r['line'])
  if key not in unique:unique[key]=r
  elif unique[key].get('result') not in ('win','loss') and r.get('result') in ('win','loss'):
   unique[key].update(result=r['result'],graded_at=r.get('graded_at'),actual=r.get('actual'))
 return list(unique.values()),dict(sources),excluded,ev

def summarize(df,col='candidate'):
 if df.empty:return dict(before=metrics(df,'incumbent'),after=metrics(df,col),gain={},selection={})
 return dict(before=metrics(df,'incumbent'),after=metrics(df,col),gain=gains(df,col),selection=selection(df,pd.Series(True,index=df.index),col),date_values=sorted(df.date.unique()))

def cohort_report(df):
 out={}
 if df.empty:return out
 out['pooled']=summarize(df)
 for (st,side),a in df.groupby(['stat','side']):out[st+'|'+side]=summarize(a)
 for (st,side,line),a in df.groupby(['stat','side','line']):out[f'{st}|{side}|{line:g}']=summarize(a)
 return out

def main():
 saved,sources,excluded,events=load_saved();by,names,gameboxes=boxes()
 games,stats,summary=core.load();current=State();fixed=State(split_toi=True)
 models={s:pickle.load(open(ROOT/f'models/v2/nhl/artifacts/p0/player_{s}.pkl','rb')) for s in ('points','shots_on_goal')}
 dump('E_MODEL_RECEIPTS.json',{s:dict(family=m.family,chain=m.chain,cols=m.cols,train_max_date=m.train_max_date,dist=type(m.dist).__name__) for s,m in models.items()})
 # Resolve player and game from native date/name + event team identity.
 native={};latest_pos={};queries=defaultdict(list);resolved=[]
 aliases={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA','MON':'MTL','WSH':'WSH'}
 for d in games:
  day=pt(d['startTimeUTC'])
  for side,other in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
   for grp in ('forwards','defense'):
    for p in d['playerByGameStats'][side].get(grp,[]):
     native[(day,str(p['playerId']))]=(d['id'],d[side]['abbrev'],d[other]['abbrev'],side=='homeTeam')
 for r in saved:
  if r.get('result') not in ('win','loss'):excluded['ungraded']+=1;continue
  ids=names.get(norm_name(r['player']),set())
  if len(ids)!=1:excluded['ambiguous_or_no_native_player']+=1;continue
  pid=next(iter(ids));day=pt(r['start']);target=native.get((day,pid))
  if target is None:excluded['no_native_final_game']+=1;continue
  gid,team,opp,home=target;e=events.get(str(r['event_id']),{})
  participants={aliases.get(e.get(k),e.get(k)) for k in ('home_abbr','away_abbr')}
  if e and team not in participants:excluded['event_team_mismatch']+=1;continue
  cut=min(day,pt(r['capture']));h=[x for x in by[pid] if x['date']<cut]
  q=dict(player=r['player'],pid=int(pid),gid=gid,event_id=str(gid),saved_event_id=str(r['event_id']),date=day,feature_cut=cut,team=team,opp=opp,home=home,stat=r['stat'],side=r['side'],line=float(r['line']),incumbent=float(r['incumbent']),y=int(r['result']=='win'),source=r['source'],capture=r['capture'],nv=r.get('market_nv'),l5_hit=sum(x['points']>0 for x in h[-5:]) if len(h)>=5 else None)
  resolved.append(q)
  if r['stat'] not in models:excluded['no_v3_feature_consumer_'+r['stat']]+=1;continue
  if not models[r['stat']].train_max_date<cut:excluded['artifact_not_strictly_earlier']+=1;continue
  queries[cut].append(q)
 # Inspect archive overlap; all historical cached native player-games are censused.
 contracts=pd.read_pickle(ROOT/'data/projection_cache/nhl_contracts.pkl')
 archive_dates=Counter(contracts.date.astype(str));missing=[];results=[];mantha=None
 queries['2026-10-30'].append(dict(player='Anthony Mantha',pid=8477511,team='NJD',opp='VGK',home=False,stat='points',side='under',line=.5,date='2026-10-30',feature_cut='2026-10-30',mantha=True))
 batches=defaultdict(list)
 for d in games:batches[d['gameDate']].append(d)
 for day in sorted(set(batches)|set(queries)):
  batch=queries.get(day,[]);fb=[];ff=[];active=[]
  for r in batch:
   pid=r['pid'];p=dict(playerId=pid,position=latest_pos.get(pid,'C'));season=str(int(day[:4])-(int(day[5:7])<7))
   f,asof=current.make(p,r['team'],r['opp'],day,season,r['home'],None);f2,asof2=fixed.make(p,r['team'],r['opp'],day,season,r['home'],None)
   assert asof<day and asof2<day
   fb.append(f);ff.append(f2);active.append(r)
  if active:
   xb=pd.DataFrame(fb);xf=pd.DataFrame(ff)
   for stat,m in models.items():
    mu=m.mean(xb);mu2=m.mean(xf)
    for i,r in enumerate(active):
     if r['stat']!=stat:continue
     # Less integer mass is CDF(ceil(line)-1); over is SF(floor(line)).
     line=r['line'] if r['side']=='over' else math.ceil(r['line'])-1
     pb=float(m.dist.sf(np.array([line]),np.array([mu[i]]))[0]);pf=float(m.dist.sf(np.array([line]),np.array([mu2[i]]))[0])
     if r['side']=='under':pb=1-pb;pf=1-pf
     z=dict(r,replay=pb,candidate=pf,mu=float(mu[i]),mu_candidate=float(mu2[i]),fallback_games=ff[i]['split_toi_fallback_games'])
     if r.get('mantha'):mantha=z
     else:results.append(z)
  for d in batches.get(day,[]):
   current.update(d,stats,summary);fixed.update(d,stats,summary)
   for side in ('homeTeam','awayTeam'):
    for grp in ('forwards','defense'):
     for p in d['playerByGameStats'][side].get(grp,[]):
      pid=p['playerId'];latest_pos[pid]=p.get('position','D' if grp=='defense' else 'C');h=fixed.ph.get(pid,[])
      if h and h[-1]['date']==day and h[-1].get('split_toi_fallback'):
       missing.append(dict(gid=d['id'],pid=pid,date=day,toi=h[-1]['toi'],source=h[-1]['split_toi_fallback_source'],es=h[-1]['es'],pp=h[-1]['pp'],sh=h[-1]['sh']))
  if batch:print(day,len(batch),'queries',flush=True)
 x=pd.DataFrame(results);exact=x[abs(x.incumbent-x.replay)<=1e-6].copy();affected=exact[abs(exact.candidate-exact.replay)>1e-12].copy();replay=x.copy();replay['incumbent']=replay.replay
 dump('E_PREDICTIONS.json',x.to_dict('records'));dump('E_RESOLVED_SAVED.json',resolved);dump('E_MISSING_SPLITS.json',missing)
 missing_keys={(str(r['gid']),str(r['pid'])) for r in missing};archive_missing=contracts[[ (str(r.gid),str(r.pid)) in missing_keys for r in contracts.itertuples()]]
 # A contract's own box is not a pregame exposure. Check preceding missing dates per player.
 md=defaultdict(list)
 for r in missing:md[str(r['pid'])].append(r['date'])
 archive_exposed=contracts[[any(d<str(r.date) for d in md[str(r.pid)]) for r in contracts.itertuples()]]
 report=dict(protocol='E_PROTOCOL.md',draws=5000,seed=103005,sources=sources,exclusions=dict(excluded),saved_resolved=len(resolved),missing_count=len(missing),missing_dates=dict(Counter(r['date'] for r in missing)),missing_sources=dict(Counter(r['source'] for r in missing)),native_games=len(games),archive_contracts=len(contracts),archive_dates=dict(archive_dates),archive_same_game_missing=len(archive_missing),archive_pregame_affected=len(archive_exposed),mismatch=dict(total=len(x),exact=len(exact),mean_absolute=float(abs(x.incumbent-x.replay).mean()),max_absolute=float(abs(x.incumbent-x.replay).max())),exact_affected=cohort_report(affected),exact_all=cohort_report(exact),replay_affected=cohort_report(replay[abs(replay.candidate-replay.incumbent)>1e-12]),replay_all=cohort_report(replay),mantha=mantha)
 report['saved_by_stat_side']={f'{st}|{side}':dict(n=len(a),exact=int((abs(a.incumbent-a.replay)<=1e-6).sum()),changed=int((abs(a.replay-a.candidate)>1e-12).sum())) for (st,side),a in x.groupby(['stat','side'])}
 primary=report['exact_affected'].get('pooled',{}).get('gain',{})
 report['proper_score_pass']=bool(primary and all(v.get('ci95') and v['ci95'][0]>0 for v in primary.values()))
 report['no_significant_stat_side_harm']=all(not(v['gain'] and any(w.get('ci95') and w['ci95'][1]<0 for w in v['gain'].values())) for k,v in report['exact_affected'].items() if k.count('|')==1)
 report['promotion_decision_source']='E_LIVE_PATH_RESULTS.json; raw distribution scores alone are not a release decision'
 dump('E_RESULTS.json',report);gates(resolved)
 print(json.dumps({k:report[k] for k in ['saved_by_stat_side','missing_count','archive_pregame_affected','mismatch','proper_score_pass','no_significant_stat_side_harm']},indent=1))

def gate_report(df):
 out=dict(before=metrics(df,'incumbent'),n_dates=sorted(df.date.unique()),rules={})
 for gate in ('gate70','gate_form'):
  a=df[df[gate]];out['rules'][gate]=dict(retained=metrics(a,'incumbent'),removed=metrics(df[~df[gate]],'incumbent'),paired_shared_score_gain=gains(a,'incumbent'),selection=selection(df,df[gate]))
  s=out['rules'][gate]['selection'];out['rules'][gate]['selection_pass']=all(v['hit_delta'] is not None and v['hit_delta']>=0 and v['ci95'] is not None and v['ci95'][0]>=0 for v in s.values())
 return out

def gates(resolved):
 # Broad saved exact-line set, then retained pre-2026 family OOF separately.
 saved=pd.DataFrame([r for r in resolved if r['stat']=='points' and r['side']=='under' and r['line']==.5 and r['l5_hit'] is not None]);saved['gate_form']=saved.l5_hit<3;saved['gate70']=saved.incumbent>=.70
 result={'saved_raw':gate_report(saved)}
 # Reuse A's strictly earlier-date calibration parameters, not current fitted calibration.
 from scripts import fit_cal_blend as fc
 folds=json.load(open(OUT/'A_extensions.json'))['cal_blend_folds']
 cal=saved.copy()
 for i,r in cal.iterrows():
  par=next((f['params'] for f in folds if f['date']==r.date),None)
  if par is None:raise ValueError('Unregistered calibration date')
  cal.loc[i,'incumbent']=fc.apply(par,dict(side='under',league='nhl',p=r.incumbent,m=None if pd.isna(r.nv) else r.nv))
 # Raw Model threshold, ranked by calibrated probability; explicit different columns.
 result['saved_ranked_calibration']=gate_report(cal)
 parts=[saved]
 for panel in ('cv','holdout'):
  p=pd.read_json(OUT/f'A_historical_{panel}_predictions.json',convert_dates=False);p['event_id']=p.gid.astype(str);p['panel']=panel
  result['historical_'+panel]=gate_report(p)
  if panel=='holdout':parts.append(p)
 pooled=pd.concat(parts,ignore_index=True);result['pooled_holdout_saved_raw']=gate_report(pooled)
 result['promotion']={g:all(result[k]['rules'][g]['selection_pass'] for k in ('saved_ranked_calibration','historical_holdout','pooled_holdout_saved_raw')) for g in ('gate70','gate_form')}
 dump('E_GATE_RESULTS.json',result);dump('E_GATE_PREDICTIONS.json',pooled.to_dict('records'))

if __name__=='__main__':main()
