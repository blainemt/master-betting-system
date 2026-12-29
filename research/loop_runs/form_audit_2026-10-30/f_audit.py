"""Wave F read-only provenance/mover/participation audit. Writes F_* only."""
import sys,json,sqlite3,math,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime,timedelta
import numpy as np
ROOT=Path(__file__).resolve().parents[3]; RUN=Path(__file__).parent
sys.path.insert(0,str(ROOT))
from engine import projection_guard as guard
from models.harness import norm_name
from scripts.model_reliability import model_source
from c_audit import boxes as nhl_boxes
from b_features import load_boxes as nba_boxes

def dt(v):return guard.stamp(v)
def day(v):return dt(v).astimezone(guard.PT).date().isoformat()
def probability(r):
 for k in ('cal_p','hit_prob','model_prob','p_model'):
  v=r.get(k)
  if isinstance(v,(int,float)) and 0<=v<=1:return float(v)
 return None

def stats(rows,pkey='p'):
 rows=[r for r in rows if r.get('y') in (0,1) and r.get(pkey) is not None]
 if not rows:return dict(n=0,games=0,dates=0,ece=None,reliability=[],hit=None,model=None,brier=None,logloss=None)
 p=np.array([r[pkey] for r in rows]);y=np.array([r['y'] for r in rows]);pclip=np.clip(p,1e-8,1-1e-8);rel=[]
 for j in range(10):
  ix=np.minimum((p*10).astype(int),9)==j
  rel.append(dict(decile=j,n=int(ix.sum()),model=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None))
 return dict(n=len(rows),games=len(set(r['event_id'] for r in rows)),dates=len(set(r['date'] for r in rows)),date_values=sorted(set(r['date'] for r in rows)),ece=sum(a['n']*abs(a['model']-a['hit']) for a in rel if a['n'])/len(rows),reliability=rel,hit=float(y.mean()),model=float(p.mean()),brier=float(np.mean((p-y)**2)),logloss=float(np.mean(-y*np.log(pclip)-(1-y)*np.log1p(-pclip))))

def contrast(a,b,kind='overconfidence'):
 # Unpaired cohort means but paired whole-event draws: shared game shocks.
 rows=a+b;games=sorted(set(r['event_id'] for r in rows))
 if not a or not b or len(games)<2:return None
 by={g:i for i,g in enumerate(games)};arr=np.zeros((len(games),4))
 for k,group in enumerate((a,b)):
  for r in group:
   v=r['p']-r['y'] if kind=='overconfidence' else r['y']
   arr[by[r['event_id']],2*k]+=v;arr[by[r['event_id']],2*k+1]+=1
 draws=np.random.default_rng(103006).integers(0,len(games),(5000,len(games)));s=arr[draws].sum(axis=1);ok=(s[:,1]>0)&(s[:,3]>0);vals=s[ok,0]/s[ok,1]-s[ok,2]/s[ok,3]
 v=arr.sum(axis=0)
 return dict(delta=float(v[0]/v[1]-v[2]/v[3]),ci=np.quantile(vals,[.025,.975]).tolist(),valid_draws=int(ok.sum()),draws=5000,games=len(games))

def paired(rows):
 if not rows:return None
 groups=sorted(set(r['event_id'] for r in rows));ix={g:i for i,g in enumerate(groups)};a=np.zeros((len(groups),3))
 for r in rows:
  p,q=np.clip([r['p'],r['q']],1e-8,1-1e-8);y=r['y'];a[ix[r['event_id']]] += [(p-y)**2-(q-y)**2,(-y*math.log(p)-(1-y)*math.log1p(-p))-(-y*math.log(q)-(1-y)*math.log1p(-q)),1]
 draws=np.random.default_rng(103006).integers(0,len(groups),(5000,len(groups)));s=a[draws].sum(axis=1);z=s[:,:2]/s[:,2,None];v=a.sum(axis=0)
 return dict(brier_gain=float(v[0]/v[2]),logloss_gain=float(v[1]/v[2]),ci=np.quantile(z,[.025,.975],axis=0).T.tolist(),draws=5000)

def mean_ci(rows, field):
 rows=[r for r in rows if r.get('y') is not None and r.get('p') is not None]
 if not rows:return None
 games=sorted(set(r['event_id'] for r in rows));idx={v:i for i,v in enumerate(games)};a=np.zeros((len(games),2))
 for r in rows:
  value=r['p']-r['y'] if field=='overconfidence' else r['y']
  a[idx[r['event_id']]] += [value,1]
 draws=np.random.default_rng(103006).integers(0,len(games),(5000,len(games)));v=a[draws].sum(axis=1);return np.quantile(v[:,0]/v[:,1],[.025,.975]).tolist()

def topn(rows):
 # Fixed 20/day, no thresholds chosen using outcomes. Separate diagnostic.
 a=[];b=[]
 for date in sorted(set(r['date'] for r in rows)):
  daily=[r for r in rows if r['date']==date]
  a+=sorted(daily,key=lambda r:(-r['p'],str(r.get('id'))))[:20]
  b+=sorted(daily,key=lambda r:(-r.get('q',r['p']),str(r.get('id'))))[:20]
 return dict(before=stats(a),after=stats(b,'q') if all('q' in r for r in b) else stats([dict(r,q=r.get('q',r['p'])) for r in b],'q'),hit_after_minus_before=contrast(b,a,'hit'))

def main():
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 events={str(r['event_id']):dict(r) for r in c.execute('select * from events')}
 picks={r['id']:dict(r) for r in c.execute('select * from pick_log')}
 payloads={}
 for path in sorted((ROOT/'data/predictions').glob('*.json')):
  if path.name.startswith(('nba_','nhl_','nfl_')):
   d=json.loads(path.read_text());payloads[(d['league'],d['date'])]=d
 print('loading completed histories',flush=True)
 nh,_,_,nha=nhl_boxes();nb,_,_=nba_boxes();hist={'nhl':nh,'nba':defaultdict(list)}
 for r in nb:hist['nba'][norm_name(r['name'])].append(r)
 for h in hist['nba'].values():h.sort(key=lambda r:(r['date'],r['gid']))
 # NBA boxes use display team names; resolve via dated prediction team_name.
 alias={}
 for (lg,date),d in payloads.items():
  if lg=='nba':
   for pl in d['players'].values():
    if pl.get('team_name'):alias[pl['team_name']]=guard.team(pl['team'],'nba')
 def team(v,lg):return alias.get(v,guard.team(v,lg))
 def classify(lg,name,pl,date):
  h=[r for r in hist.get(lg,{}).get(norm_name(name),[]) if r['date']<date]
  if not h or not pl or not pl.get('team'):return None
  current=team(pl['team'],lg);counts=Counter(team(r['team'],lg) for r in h);modal,n=counts.most_common(1)[0]
  # Strict majority, ties/no-majority unknown rather than a plurality mover.
  if n<=len(h)/2:return None
  consecutive=0
  for r in reversed(h):
   if team(r['team'],lg)!=current:break
   consecutive+=1
  old=[r for r in h if r['date'].startswith('2025')]
  return dict(mover=modal!=current,current_team=current,history_team=modal,history_n=len(h),current_team_spell_prior_games=consecutive,latest_2025_diff=bool(old and team(old[-1]['team'],lg)!=current))
 inventories=[]
 for (lg,date),d in sorted(payloads.items()):
  if lg not in hist:continue
  flags=[classify(lg,name,pl,date) for name,pl in d['players'].items()]
  valid=[v for v in flags if v]
  inventories.append(dict(league=lg,date=date,projection_generated=d.get('generated'),roster_players=len(flags),scored_players=sum(bool(pl.get('markets')) for pl in d['players'].values()),history_classified=len(valid),movers=sum(v['mover'] for v in valid),latest_2025_diff=sum(v['latest_2025_diff'] for v in valid),unknown=len(flags)-len(valid)))
 print('history loaded; collecting frozen lists',flush=True)
 ranked={};allrows={};grade_lookup={(r['snapshot_id'],r['idx']):r['result'] for r in c.execute('select * from list_grades')}
 guard_rows=[];integer_rows=[];raw_rank_count=Counter()
 for sr in c.execute('select * from list_snapshots order by created_at,id'):
  if sr['list_date']>'2026-10-30':continue
  for i,original in enumerate(json.loads(sr['rows_json'])):
   r=dict(original);eid=str(r.get('event_id'));e=events.get(eid,{})
   if not r.get('player') or not r.get('market','').startswith('PROP:'):continue
   r={**e,**r};r['event_id']=eid;r['date']=sr['list_date'];r['capture']=sr['created_at']
   if not r.get('start_utc') or dt(r['capture'])>=dt(r['start_utc']):continue
   grade=grade_lookup.get((sr['id'],i)) or picks.get(r.get('pick_log_id',r.get('id')),{}).get('result') or r.get('result')
   r['y']=1 if grade=='win' else 0 if grade=='loss' else None;r['p']=probability(r)
   key=(r['date'],eid,norm_name(r['player']),r['market'],r.get('line'),r.get('selection'))
   if sr['tag']=='list:unders' and r.get('league')=='nhl':
    raw_rank_count['nhl_saved_rows']+=1
    ranked.setdefault(key,r)
   if sr['tag'].startswith(('list:top100_all:','list:top50_props:')):allrows.setdefault(key,r)
 for r in allrows.values():
  if r['p'] is None:continue
  lg=r['league'];mk=r['market'].removeprefix('PROP:');found=None
  for date in (r['date'],(datetime.fromisoformat(r['date'])-timedelta(days=1)).date().isoformat()):
   d=payloads.get((lg,date),{});pl=d.get('players',{}).get(norm_name(r['player']),{});m=pl.get('markets',{}).get(mk,{})
   if m:found=(d,pl,m,date);break
  if not found:continue
  d,pl,m,pdate=found;r=dict(r,projection_date=pdate,projection_generated=d.get('generated'),projection_team=pl.get('team'),projection_event=pl.get('event_id'))
  why=guard.reason(d,pl,r,r['date'],r['capture']);r['guard_reason']=why
  guard_rows.append(r)
  if r.get('selection')=='under' and r.get('line') is not None and float(r['line']).is_integer():
   pmf=m.get('pmf');k=int(r['line'])
   if pmf and 0<=k<len(pmf):
    # Diagnostic PMF branch; frozen top_lists already excludes push, so
    # this is UI legacy sensitivity, not a claim frozen rows were wrong.
    z=dict(r,p=1-sum(pmf[:k+1]),q=sum(pmf[:k]),push=pmf[k]);z['p']=1-z['p'];integer_rows.append(z)
 part=[]
 for r in ranked.values():
  known=(r.get('lineup_status')=='confirmed_starter' or r.get('in_lineup') is True or r.get('starter') is True or r.get('pregame_starter') is True)
  part.append(dict(r,unknown=not known))
 # Earliest pregame model-bearing contracts, attach terminal grades without
 # replacing the original probability. All saved model-source October rows.
 unique={}
 for r in sorted(picks.values(),key=lambda r:(r.get('shown_at') or '',r['id'])):
  if r['league'] not in hist or not r.get('player') or not r.get('market','').startswith('PROP:') or not model_source(r):continue
  e=events.get(str(r['event_id']),{});start=r.get('start_utc') or e.get('start_utc')
  if not start or not r.get('shown_at') or dt(r['shown_at'])>=dt(start) or not '2026-10-01'<=day(start)<='2026-10-29':continue
  key=(r['league'],r['event_id'],norm_name(r['player']),r['market'],r['selection'],r['line'])
  if key not in unique and probability(r) is not None:unique[key]=dict(r,date=day(start),p=probability(r),y=None)
  if key in unique and r['result'] in ('win','loss'):unique[key]['y']=int(r['result']=='win')
 moverrows=[];unknown=Counter()
 for r in unique.values():
  if r['y'] is None:continue
  d=payloads.get((r['league'],r['date']),{});pl=d.get('players',{}).get(norm_name(r['player']))
  flags=classify(r['league'],r['player'],pl,r['date'])
  if flags is None:unknown[r['league']]+=1;continue
  moverrows.append(dict(r,**flags))
 out=dict(parameters=dict(draws=5000,seed=103006,N=10,shrink_weight=.5,max_age_hours=24),roster_exposure=inventories,source_history=dict(nhl=nha,nba_rows=len(nb),nba_players=len(hist['nba'])),participation=dict(snapshot_rows=dict(raw_rank_count),unique_nhl_ranked_rows=len(part),unknown=stats([r for r in part if r['unknown']]),known=stats([r for r in part if not r['unknown']]),hit_unknown_minus_known=contrast([r for r in part if r['unknown'] and r['y'] is not None],[r for r in part if not r['unknown'] and r['y'] is not None],'hit')),guards=dict(reconstructable=len(guard_rows),would_abstain=dict(Counter(r['guard_reason'] for r in guard_rows if r['guard_reason'])),affected_before=stats([r for r in guard_rows if r['guard_reason']]),after_scored=stats([r for r in guard_rows if not r['guard_reason']]),affected_after=stats([]),note='Sensitivity using currently retained daily payloads; overwrite/issuance timing can differ from original. Not certified historical causal replay. Abstention has no after probability or paired proper score.'),integer_ui_sensitivity=dict(n=len(integer_rows),before=stats(integer_rows),after=stats(integer_rows,'q'),paired=paired([r for r in integer_rows if r['y'] is not None]),note='Counterfactual UI 1-over vs strict-under on count PMFs; frozen top_lists already handles push correctly. No claim these rows were actually displayed via the UI.'),movers={},missing_roster_or_majority=dict(unknown))
 for lg in hist:
  a=[r for r in moverrows if r['league']==lg and r['mover']];b=[r for r in moverrows if r['league']==lg and not r['mover']];contrast_result=contrast(a,b)
  test=[]
  if contrast_result and contrast_result['ci'][0]>0:
   for r in a:
    if r['current_team_spell_prior_games']>=10:continue
    market=r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob')
    if market is not None and 0<market<1:test.append(dict(r,q=.5*r['p']+.5*market))
  out['movers'][lg]=dict(movers=stats(a),nonmovers=stats(b),overconfidence_movers_minus_nonmovers=contrast_result,shrink_triggered=bool(contrast_result and contrast_result['ci'][0]>0),shrink_before=stats(test),shrink_after=stats(test,'q'),shrink_losses=paired(test),current_incumbent_proof=False,note='Saved captured cal_p else raw model_prob; exact-current-live model/version replay not certified. No promotion from retrospective roster proxy or uncertified saved baseline.')
  out['movers'][lg]['movers']['model_minus_hit_ci'] = mean_ci(a,'overconfidence')
  out['movers'][lg]['nonmovers']['model_minus_hit_ci'] = mean_ci(b,'overconfidence')
  out['movers'][lg]['shrink_top20_affected_diagnostic'] = topn(test) if test else None
  out['movers'][lg]['by_side']={side:dict(movers=stats([r for r in a if r['selection']==side]),nonmovers=stats([r for r in b if r['selection']==side])) for side in ('over','under')}
 # Separate saved frozen-list and locked-forecast cohorts: no pooling.
 supplement={}
 snapshot_movers=[]
 for r in allrows.values():
  if r.get('y') is None or r.get('p') is None or r.get('league') not in hist:continue
  pl=payloads.get((r['league'],r['date']),{}).get('players',{}).get(norm_name(r['player']))
  flags=classify(r['league'],r['player'],pl,r['date'])
  if flags:snapshot_movers.append(dict(r,**flags))
 locked=[]
 for rr in c.execute("select * from forecasts where y is not null and league in ('nba','nhl')"):
  r=dict(rr)
  if not r.get('start_utc') or not r.get('locked_at') or dt(r['locked_at'])>=dt(r['start_utc']):continue
  date=day(r['start_utc'])
  if not '2026-10-01'<=date<='2026-10-29':continue
  pl=payloads.get((r['league'],date),{}).get('players',{}).get(norm_name(r['player']))
  flags=classify(r['league'],r['player'],pl,date)
  if flags and r['prob'] is not None:locked.append(dict(r,**flags,date=date,p=r['prob']))
 for label,collection in [('frozen_lists',snapshot_movers),('locked_forecasts',locked)]:
  supplement[label]={}
  groups=sorted(set((r['league'],r.get('model','saved_list')) for r in collection))
  for lg,model in groups:
   a=[r for r in collection if r['league']==lg and r.get('model','saved_list')==model and r['mover']];b=[r for r in collection if r['league']==lg and r.get('model','saved_list')==model and not r['mover']]
   supplement[label][lg+'|'+model]=dict(movers=stats(a),nonmovers=stats(b),model_minus_hit_delta=contrast(a,b))
 out['supplementary_saved_cohorts']=supplement
 scored_exposure=[]
 for lg,date in sorted(set((r['league'],r['date']) for r in allrows.values() if r['league'] in hist)):
  players={norm_name(r['player']) for r in allrows.values() if r['league']==lg and r['date']==date and r.get('p') is not None}
  flags=[classify(lg,n,payloads.get((lg,date),{}).get('players',{}).get(n),date) for n in players]
  scored_exposure.append(dict(league=lg,date=date,unique_scored_players=len(players),classified=sum(v is not None for v in flags),movers=sum(v['mover'] for v in flags if v)))
 out['frozen_scored_exposure']=scored_exposure
 integer_picks=[r for r in picks.values() if r.get('player') and r.get('market','').startswith('PROP:') and r.get('selection')=='under' and r.get('line') is not None and float(r['line']).is_integer()]
 out['integer_saved_under_inventory']=dict(raw_rows=len(integer_picks),model_bearing=sum(r.get('model_prob') is not None for r in integer_picks),graded=sum(r.get('result') in ('win','loss') for r in integer_picks),unique_contracts=len(set((r['event_id'],r['player'],r['market'],r['line']) for r in integer_picks)))
 source_files=['B_source_inventory.json','C_SOURCE_AUDIT.json','D_INVENTORY.json','A_extensions.json','C_ARCHIVE_RESULTS.json']
 out['source_reconciliation']={p:dict(sha256=hashlib.sha256((RUN/p).read_bytes()).hexdigest(),note='Read prior source inventory/results; shared graded observations not pooled with current saved cohorts.') for p in source_files if (RUN/p).exists()}
 c.close()
 # Keep review artifacts compact: exclude quote ladders/irrelevant UI text.
 keep={'date','league','event_id','player','market','selection','line','p','q','y','guard_reason','projection_date','projection_generated','projection_team','projection_event','capture','mover','current_team','history_team','history_n','current_team_spell_prior_games','latest_2025_diff','model_version','id','unknown','push'}
 guard_rows=[{k:v for k,v in r.items() if k in keep} for r in guard_rows]
 moverrows=[{k:v for k,v in r.items() if k in keep} for r in moverrows]
 for name,value in [('F_RESULTS.json',out),('F_MOVER_ROWS.json',moverrows),('F_GUARD_ROWS.json',guard_rows),('F_INTEGER_ROWS.json',integer_rows),('F_PARTICIPATION_ROWS.json',part)]:
  (RUN/name).write_text(json.dumps(value,indent=2,default=str,allow_nan=False)+'\n')
 print(json.dumps({k:v for k,v in out.items() if k not in ('roster_exposure','movers')},default=str)[:3000],flush=True)
if __name__=='__main__':main()
