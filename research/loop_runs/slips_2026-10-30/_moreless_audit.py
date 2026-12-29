import sys
sys.dont_write_bytecode=True
import json,sqlite3,math,csv,hashlib,importlib.util
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from collections import defaultdict,Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent/'raw/moreless_refresh';sys.path.insert(0,str(ROOT))
from scripts.model_reliability import model_source
from models.harness import norm_name
PT=ZoneInfo('America/Los_Angeles');SEED=103030;DRAWS=5000

def ro(name):
 c=sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def dt(s):return datetime.fromisoformat(str(s).replace('Z','+00:00'))
def day(s):return dt(s).astimezone(PT).date().isoformat()
def valid(p):return isinstance(p,(float,int)) and math.isfinite(p) and 0<=p<=1
def stat(m):return str(m).removeprefix('PROP:').removeprefix('player_')
def dump(n,x):(OUT/n).write_text(json.dumps(x,indent=1,allow_nan=False,default=str)+'\n')
def key(r,venue=True):return (r['league'],str(r['event_id']),norm_name(r.get('player') or ''),stat(r['market']),r['side'],r['line'])+((r.get('venue'),) if venue else ())
def ci(values,events):
 v=np.asarray(values,float)
 if v.ndim==1:v=v[:,None]
 u,ix=np.unique(np.asarray(events,str),return_inverse=True)
 if len(u)<2:return None
 sums=np.zeros((len(u),v.shape[1]));np.add.at(sums,ix,v);ns=np.bincount(ix)
 ix=np.random.default_rng(SEED).integers(0,len(u),(DRAWS,len(u)))
 z=sums[ix].sum(1)/ns[ix].sum(1)[:,None]
 return np.quantile(z,[.025,.975],axis=0).T.tolist()
def loss(p,y):
 p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y,float)
 return np.column_stack(((p-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)))
def summary(rs):
 if not rs:return dict(n=0,games=0)
 p=np.array([r['p'] for r in rs]);y=np.array([r['y'] for r in rs]);g=[r['event'] for r in rs]
 iv=ci(np.column_stack((y,y-p)),g);nv=[r['nv'] for r in rs if valid(r.get('nv'))]
 out=dict(n=len(rs),games=len(set(g)),dates=sorted({r['slate'] for r in rs}),wins=int(y.sum()),model=float(p.mean()),hit=float(y.mean()),hit_ci95=iv[0] if iv else None,residual=float((y-p).mean()),residual_ci95=iv[1] if iv else None,book_n=len(nv),book=float(np.mean(nv)) if nv else None,brier=float(loss(p,y)[:,0].mean()),logloss=float(loss(p,y)[:,1].mean()),degenerate=bool(np.all(y==y[0])))
 out['assessment']='unproven'
 if iv and iv[1][1]<0:out['assessment']='overrated'
 if iv and iv[0][1]<.85 and p.min()>=.85:out['assessment']='inconsistent_with_85'
 if iv and iv[0][0]>=.85 and len(set(g))>=10 and not out['degenerate'] and iv[1][0]<=0<=iv[1][1]:out['assessment']='descriptive_support_85'
 return out
BANDS=[(0,.6,'<60'),(.6,.7,'60-70'),(.7,.8,'70-80'),(.8,.85,'80-85'),(.85,.9,'85-90'),(.9,1.0001,'90+')]
def band(p):return next(n for lo,hi,n in BANDS if lo<=p<hi)
def gapband(r):
 if not valid(r.get('nv')):return 'missing'
 d=r['p']-r['nv']
 return next(n for lo,hi,n in [(-2,0,'<0'),(0,.05,'0-5'),(.05,.1,'5-10'),(.1,.15,'10-15'),(.15,.2,'15-20'),(.2,2,'20+')] if lo-1e-12<=d<hi-1e-12)
def grouped(rows,fn):
 groups=defaultdict(list)
 for r in rows:groups[' | '.join(map(str,fn(r)))].append(r)
 return {k:summary(rs) for k,rs in sorted(groups.items())}
def load():
 old=json.loads((ROOT/'research/loop_runs/fix_2026-10-29/F3_panel.json').read_text());base=[]
 for v in old:
  if v['panel'] not in ('dabble','kalshi_saved') or v.get('side') not in ('under','over') or not v.get('player') or not valid(v.get('p')):continue
  r=dict(v);r['venue']='Dabble' if v['panel']=='dabble' else 'Kalshi';r['slate']=v.get('slate') or v['date'];r['source']='F3 canonical:'+str(v.get('source'));r['market']='player_'+v['stat'];r['event']=r['league']+':'+str(r.get('event_id') or r['event']).removeprefix(r['league']+':');r['event_id']=r['event'].split(':')[-1];r['shown']=v.get('shown') or v.get('capture');base.append(r)
 c=ro('master');raw=[dict(r) for r in c.execute("select p.*,coalesce(p.start_utc,e.start_utc) st from pick_log p left join events e using(event_id) where p.league in ('nba','nhl','nfl') and p.market like 'PROP:%' and p.selection in ('under','over') order by p.shown_at,p.id")]
 grades=defaultdict(list);audit=Counter();first={}
 for v in raw:
  r=dict(v,side=v['selection']);k=key(r)
  if v.get('result') in ('win','loss'):grades[k].append((int(v['result']=='win'),v.get('graded_at')))
  if not v.get('st') or not v.get('shown_at') or dt(v['shown_at'])>=dt(v['st']) or day(v['st'])>='2026-10-30' or 'placed_in_game' in str(v.get('flags') or ''):audit['not_historical_pregame']+=1;continue
  if not valid(v.get('model_prob')) or not model_source(v):audit['missing_or_nonmodel']+=1;continue
  first.setdefault(k,dict(id=v['id'],source='pick_log',venue=v['venue'],league=v['league'],event=v['league']+':'+str(v['event_id']),event_id=str(v['event_id']),player=v['player'],market=v['market'].removeprefix('PROP:'),side=v['selection'],line=v['line'],p=v['model_prob'],nv=v['market_nv'] if valid(v.get('market_nv')) else None,m=v['market_nv'] if valid(v.get('market_nv')) else v.get('fair_prob'),shown=v['shown_at'],slate=day(v['st']),model_version=v.get('model_version'),actual=v.get('actual')))
 raw_by_id={str(v['id']):v for v in raw}
 for r in base:
  v=raw_by_id.get(str(r['id']))
  if v and key(dict(v,side=v['selection']))==key(r) and valid(v.get('model_prob')) and abs(v['model_prob']-r['p'])<1e-10:r['model_version']=v.get('model_version')
 unique={key(r):r for r in base};audit['canonical_saved_rows']=len(unique)
 for k,r in first.items():
  ys={v[0] for v in grades[k]}
  if k in unique:
   if ys and unique[k]['y'] not in ys:audit['canonical_db_grade_disagreement']+=1
   continue
  if len(ys)!=1:
   audit['no_grade' if not ys else 'conflicting_grade']+=1;continue
  r.update(y=next(iter(ys)),graded=min((x[1] for x in grades[k] if x[1]),default=None));unique[k]=r;audit['added_db_'+str(r['venue'])]+=1
 # Research model forecasts are separate per family and first exact model contract.
 forecasts=[];seen=set()
 for v in c.execute("select * from forecasts where y is not null and prob is not null and locked_at<start_utc and league in ('nba','nhl','nfl') order by locked_at,id"):
  v=dict(v)
  if day(v['start_utc'])>='2026-10-30' or not v.get('player') or not valid(v['prob']):continue
  k=(v['model'],v['league'],v['event_id'],v['player'],v['market'],v['line'])
  if k in seen:continue
  seen.add(k);side='over' if v['prob']>=.5 else 'under';p=v['prob'] if side=='over' else 1-v['prob'];nv=v['nv_prob'];nv=nv if side=='over' or nv is None else 1-nv
  forecasts.append(dict(id=v['id'],model=v['model'],league=v['league'],event=v['league']+':'+str(v['event_id']),event_id=str(v['event_id']),player=v['player'],market=v['market'],side=side,line=v['line'],p=p,nv=nv,y=int(v['y']==1) if side=='over' else int(v['y']==0),shown=v['locked_at'],slate=day(v['start_utc']),venue='research_forecast'))
 audit['raw_pick_rows']=len(raw);audit['raw_graded_forecasts']=c.execute('select count(*) from forecasts where y is not null').fetchone()[0];c.close()
 return list(unique.values()),forecasts,dict(audit)
def tables(rows):
 fns={'sport_side':lambda r:(r['league'],r['side']),'sport_side_market':lambda r:(r['league'],r['side'],stat(r['market'])),'sport_side_market_line':lambda r:(r['league'],r['side'],stat(r['market']),r['line']),'sport_side_band':lambda r:(r['league'],r['side'],band(r['p'])),'sport_side_market_band':lambda r:(r['league'],r['side'],stat(r['market']),band(r['p'])),'sport_side_market_line_band':lambda r:(r['league'],r['side'],stat(r['market']),r['line'],band(r['p'])),'sport_side_gap':lambda r:(r['league'],r['side'],gapband(r)),'sport_side_market_gap':lambda r:(r['league'],r['side'],stat(r['market']),gapband(r)),'date_sport_side':lambda r:(r['slate'],r['league'],r['side']),'85plus_market':lambda r:(r['league'],r['side'],stat(r['market'])),'85plus_line':lambda r:(r['league'],r['side'],stat(r['market']),r['line']),'sport_side_version':lambda r:(r['league'],r['side'],r.get('model_version') or 'not retained')}
 return {name:grouped([r for r in rows if r['p']>=.85] if name.startswith('85plus') else rows,fn) for name,fn in fns.items()}
def fixed_f1():
 path=ROOT/'research/loop_runs/fix_2026-10-29/F1_predictions_with_1029.json';rs=json.loads(path.read_text())
 def score(v):
  if not v:return dict(n=0)
  y=[r['y'] for r in v];base=[r['honest'] for r in v];cand=[.5*(r['honest']+r['nv']) for r in v];gain=loss(base,y)-loss(cand,y)
  return dict(n=len(v),games=len({r['event'] for r in v}),gain=gain.mean(0).tolist(),gain_ci95=ci(gain,[r['event'] for r in v]),baseline_losses=loss(base,y).mean(0).tolist(),candidate_losses=loss(cand,y).mean(0).tolist())
 spec=importlib.util.spec_from_file_location('moreless_f1',ROOT/'research/loop_runs/fix_2026-10-29/f1_evaluate.py');f1=importlib.util.module_from_spec(spec);spec.loader.exec_module(f1);f1.SEED=SEED;f1.DRAW=DRAWS
 for r in rs:r['half_all']=.5*(r['honest']+r['nv'])
 sel=f1.selection_comparison(rs,'half_all',20,False);selected=[]
 for d in sorted({r['slate'] for r in rs}):selected+=f1.select([r for r in rs if r['slate']==d],'honest',20,False)
 return dict(formula='0.5 Honest + 0.5 explicit saved no-vig',parameter_source='F1_PROTOCOL.md; frozen before prior tests; reused final G extension',pooled=score(rs),by_date={d:score([r for r in rs if r['slate']==d]) for d in sorted({r['slate'] for r in rs})},incumbent_selected=score(selected),top20=sel,promotion=False,reason='Broad probability win does not pass scoped selected-cohort and top20 gates; no new search')
def main():
 rows,forecasts,audit=load();rows.sort(key=lambda r:(r['slate'],r.get('shown') or '',str(r['id'])));dump('contracts.json',rows);dump('forecast_contracts.json',forecasts)
 dab=[r for r in rows if r['venue']=='Dabble'];kal=[r for r in rows if r['venue']=='Kalshi'];other=[r for r in rows if r['venue'] not in ('Dabble','Kalshi')]
 pools={'Dabble':dab,'Kalshi_saved':kal,'other_venues':other};result=dict(status='NOT_PROMOTABLE',generated_at=datetime.now(timezone.utc).isoformat(),draws=DRAWS,seed=SEED,protocol='PROTOCOL.md',audit=audit,promotion=False,coverage={n:summary(v) for n,v in pools.items()},panels={n:tables(v) for n,v in pools.items()},forecast_research=grouped(forecasts,lambda r:(r['league'],r['model'],r['side'],band(r['p']))),fixed_f1=fixed_f1())
 result['venue_coverage']=grouped(rows,lambda r:(r['venue'],r['league']))
 result['big_gap_under_15plus']=grouped([r for r in dab if valid(r.get('nv')) and r['p']-r['nv']>=.15 and r['side']=='under'],lambda r:(r['league'],r['side']))
 result['assessments']={panel:{k:s for k,s in tabs['85plus_market'].items() if s['assessment']!='unproven'} for panel,tabs in result['panels'].items()}
 result['limitations']=['Dabble-labeled historical rows lack full public-board and injury execution receipts; saved probabilities only.', 'No current slate outcomes used; historical reused dates are not fresh blind evidence.', 'Captured market_nv can be interpolated; no later-value backfill.', 'Parallel model-family research forecasts and retrospective floors not pooled with served Dabble.', 'Game intervals are marginal; no multiplicity or training-refit uncertainty; single-game CIs unavailable.']
 dump('results.json',result)
 with (OUT/'calibration_cells.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['panel','table','cell','n','games','wins','model','hit','hit_lo','hit_hi','residual','residual_lo','residual_hi','book_n','book','assessment'])
  for panel,tabs in result['panels'].items():
   for name,cells in tabs.items():
    for k,s in cells.items():w.writerow([panel,name,k,s['n'],s['games'],s['wins'],s['model'],s['hit'],*(s['hit_ci95'] or [None,None]),s['residual'],*(s['residual_ci95'] or [None,None]),s['book_n'],s['book'],s['assessment']])
 print(json.dumps({'coverage':{k:(v['n'],v['games']) for k,v in result['coverage'].items()},'audit':audit,'f1':result['fixed_f1']},default=str),flush=True)
if __name__=='__main__':main()
