"""Wave C: research-only NHL increments. Inputs immutable; SQLite always mode=ro."""
import json, math, sqlite3, sys
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize_scalar
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from models.harness import norm_name
RUN=Path(__file__).parent
PT=ZoneInfo('America/Los_Angeles')
FEATURES=('form_discrepancy','toi_trend','pp_trend','opponent_trend','trade_context','early_shrink','game_total','spread')
PRIOR={'shots_on_goal':1.5576436187283813,'points':.45}
SEED=103003; DRAWS=5000

def dt(s):
 d=datetime.fromisoformat(s.replace('Z','+00:00'))
 if d.tzinfo is None: raise ValueError('timezone required')
 return d

def day(s):return dt(s).astimezone(PT).date().isoformat()
def season(d):return int(d[:4])-(int(d[5:7])<7)
def ro(p):
 c=sqlite3.connect(f'file:{p}?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c

def reserved(r):return r['stat']=='points' and r['side']=='under' and r['line']==.5

def prior(h,date,capture):
 return [r for r in h if r['date']<date and dt(r['start'])+timedelta(hours=6)<dt(capture)]

def features(h,opp,r):
 """All observations supplied are explicitly embargoed again, even in tests."""
 h=prior(h,r['date'],r['capture']);opp=prior(opp,r['date'],r['capture'])
 out={k:None for k in FEATURES}
 if len(h)<3:return out
 st=r['stat'];key='sog' if st=='shots_on_goal' else 'points';s=[x for x in h if season(x['date'])==season(r['date'])]
 mu=r.get('mu');sign=1 if r['side']=='over' else -1
 sm=(sum(x[key] for x in s)+10*PRIOR[st])/(len(s)+10)
 recent=.5*sum((sum(x[key] for x in h[-n:])+5*sm)/(len(h[-n:])+5) for n in (5,10))
 if mu is not None and math.isfinite(mu) and mu>0:
  out['form_discrepancy']=math.log(max(recent,.01)/mu)
  out['early_shrink']=math.log(max(sm,.01)/mu)*10/(10+len(s))
 for name,k,pseudo,stabilizer in [('toi_trend','toi',14.,0.),('pp_trend','pp',1.,.25)]:
  # Actual PP observations only; no missing->zero conversion.
  hh=[x for x in h if x.get(k) is not None];ss=[x for x in s if x.get(k) is not None]
  if len(hh)<3 or (name=='pp_trend' and len(hh[-10:])!=len(h[-10:])):continue
  base=(sum(x[k] for x in ss)+10*pseudo)/(len(ss)+10)
  recent=.5*sum(np.mean([x[k] for x in hh[-n:]]) for n in (5,10))
  out[name]=math.log((recent+stabilizer)/(base+stabilizer)) if recent+stabilizer>0 else None
 os=[x for x in opp if season(x['date'])==season(r['date'])]
 if len(opp)>=3:
  k,pseudo=('sa',30.) if st=='shots_on_goal' else ('ga',3.)
  short=(sum(x[k] for x in opp[-10:])+10*pseudo)/(len(opp[-10:])+10)
  full=(sum(x[k] for x in os)+10*pseudo)/(len(os)+10)
  out['opponent_trend']=math.log(short/full)
 old=[x['team'] for x in h if season(x['date'])==season(r['date'])-1]
 if old and r.get('team'):
  mode=Counter(old).most_common(1)[0][0];n=sum(x['team']==r['team'] for x in s)
  out['trade_context']=float(mode!=r['team'])*10/(10+n)
 return {k:float(np.clip(v,-1,1))*sign if v is not None else None for k,v in out.items()}

def boxes():
 extras={}
 for folder in ('nhl_v2/stats','nhl_v2/complete_stats'):
  for p in sorted((ROOT/'data/raw'/folder).glob('*.json')):
   for v in json.loads(p.read_text()).get('data',[]):
    if v.get('gameId') and v.get('playerId'):
     pp=v.get('ppTimeOnIce',v.get('ppTimeOnIcePerGame'))
     if pp is not None:extras[(str(v['gameId']),str(v['playerId']))]=float(pp)/60
 names=json.loads((ROOT/'data/raw/nhl_names.json').read_text())
 contracts=pd.read_pickle(ROOT/'data/projection_cache/nhl_contracts.pkl')
 for pid,g in contracts.groupby('pid'):
  if g.player.map(norm_name).nunique()==1:names.setdefault(str(pid),str(g.player.iloc[0]))
 ph=defaultdict(list);th=defaultdict(list);schedule={};seen=set();audit=Counter()
 for folder in ('nhl_v2/box','nhl_box'):
  for p in sorted((ROOT/'data/raw'/folder).glob('*.json')):
   d=json.loads(p.read_text());gid=str(d.get('id',''))
   if gid in seen or d.get('gameState') not in ('OFF','FINAL') or not d.get('playerByGameStats'):continue
   seen.add(gid);date=day(d['startTimeUTC']);start=d['startTimeUTC']
   if date>'2026-10-29':continue
   home,away=d['homeTeam']['abbrev'],d['awayTeam']['abbrev'];schedule[gid]=(date,home,away)
   for side,other in [('homeTeam','awayTeam'),('awayTeam','homeTeam')]:
    team=d[side]['abbrev'];opp=d[other]['abbrev']
    th[team].append(dict(date=date,start=start,sa=d[other].get('sog',0),ga=d[other].get('score',0)))
    for group in ('forwards','defense'):
     for v in d['playerByGameStats'][side].get(group,[]):
      a=str(v.get('toi','0:00')).split(':');toi=float(a[0])+float(a[1])/60 if len(a)==2 else 0
      if toi<=0:continue
      pid=str(v['playerId']);name=names.get(pid)
      if not name: audit['unknown_name']+=1;continue
      ph[norm_name(name)].append(dict(pid=pid,gid=gid,date=date,start=start,team=team,opp=opp,home=side=='homeTeam',sog=v.get('sog',0),points=v.get('goals',0)+v.get('assists',0),toi=toi,pp=extras.get((gid,pid))))
      audit['player_games']+=1;audit['pp_observed']+=int((gid,pid) in extras)
 ambiguous=[n for n,h in ph.items() if len({x['pid'] for x in h})>1]
 for n in ambiguous:del ph[n]
 audit['ambiguous_name_keys_excluded']=len(ambiguous)
 for h in list(ph.values())+list(th.values()):h.sort(key=lambda x:(x['date'],x['start']))
 audit['games']=len(schedule)
 return ph,th,schedule,dict(audit)

def ci(values,games):
 a=np.asarray(values,float)
 if a.ndim==1:a=a[:,None]
 ids,ix=np.unique(np.asarray(games,str),return_inverse=True)
 if len(ids)<2:return None
 sums=np.zeros((len(ids),a.shape[1]));np.add.at(sums,ix,a);ns=np.bincount(ix)
 rng=np.random.default_rng(SEED);draw=rng.integers(len(ids),size=(DRAWS,len(ids)))
 z=sums[draw].sum(1)/ns[draw].sum(1)[:,None]
 return np.quantile(z,[.025,.975],axis=0).T.tolist()

def loss(p,y):
 p=np.clip(np.asarray(p,float),1e-6,1-1e-6);y=np.asarray(y)
 return np.column_stack(((p-y)**2,-y*np.log(p)-(1-y)*np.log1p(-p)))

def reliability(p,y):
 p=np.asarray(p);y=np.asarray(y);bins=[];ece=0.
 for i in range(10):
  z=(p>=i/10)&(p<(i+1)/10 if i<9 else p<=1)
  n=int(z.sum());pred=float(p[z].mean()) if n else None;hit=float(y[z].mean()) if n else None
  bins.append(dict(lo=i/10,hi=(i+1)/10,n=n,pred=pred,hit=hit))
  if n:ece+=n*abs(pred-hit)/len(p)
 return dict(ece=ece,deciles=bins)

def score(rows,field):
 if not rows:return dict(n=0,games=0,dates=[],gain=None,ci95=None,pass_losses=False)
 p=np.array([r['base'] for r in rows]);q=np.array([r[field] for r in rows]);y=np.array([r['y'] for r in rows]);gg=[r['event'] for r in rows]
 g=loss(p,y)-loss(q,y);c=ci(g,gg)
 return dict(n=len(rows),games=len(set(gg)),dates=sorted({r['date'] for r in rows}),gain=g.mean(0).tolist(),ci95=c,pass_losses=bool(c and all(v[0]>0 for v in c)),before=loss(p,y).mean(0).tolist(),after=loss(q,y).mean(0).tolist(),hit_before=float(y.mean()),hit_after=float(y.mean()),hit_ci95=ci(y,gg),reliability_before=reliability(p,y),reliability_after=reliability(q,y))

def trainable(r,date,capture):
 return not r.get('descriptive_only') and r['date']<date and bool(r.get('graded')) and dt(r['graded'])<dt(capture)

def fit(train,k):
 x=np.array([r['x'][k] for r in train]);p=logit(np.clip([r['base'] for r in train],1e-6,1-1e-6));y=np.array([r['y'] for r in train])
 def objective(b):
  z=p+b*x;return float(np.sum(np.logaddexp(0,z)-y*z)+10*b*b)
 opt=minimize_scalar(objective,bounds=(-5,5),method='bounded')
 if not opt.success:raise RuntimeError(opt.message)
 return float(opt.x)

def walk(rows):
 fits=[]
 for k in FEATURES:
  for r in rows:r[k]=r['base']
  for date in sorted({r['date'] for r in rows if not r.get('descriptive_only')}):
   for st in PRIOR:
    test=[r for r in rows if r['date']==date and r['stat']==st and not r.get('descriptive_only')]
    if not test:continue
    cutoff=min(r['capture'] for r in test)
    tr=[r for r in rows if r['stat']==st and r['x'][k] is not None and trainable(r,date,cutoff)]
    if len(tr)<25 or len({r['event'] for r in tr})<5:continue
    b=fit(tr,k);fits.append(dict(feature=k,date=date,stat=st,beta=b,n=len(tr),games=len({r['event'] for r in tr}),max_train_date=max(r['date'] for r in tr),capture_cutoff=cutoff,max_grade=max(r['graded'] for r in tr)))
    for r in test:
     if r['x'][k] is not None:r[k]=float(np.clip(expit(logit(r['base'])+b*r['x'][k]),max(.001,r['base']-.05),min(.999,r['base']+.05)))
 return fits

def select(rows,field):
 out=[];games=Counter();players=Counter()
 for r in sorted(rows,key=lambda r:(-r[field],str(r['id']))):
  p=(r['event'],norm_name(r['player']))
  if games[r['event']]>=4 or players[p]>=2:continue
  out.append(r);games[r['event']]+=1;players[p]+=1
  if len(out)==20:break
 return out

def selection(rows,k):
 a=[];b=[]
 for d in sorted({r['date'] for r in rows}):
  dayrows=[r for r in rows if r['date']==d];a+=select(dayrows,'base');b+=select(dayrows,k)
 games=sorted({r['event'] for r in a+b})
 if not a or not b:return dict(n_before=0,n_after=0,hit_delta_ci95=None)
 vals=[]
 for g in games:
  aa=[r['y'] for r in a if r['event']==g];bb=[r['y'] for r in b if r['event']==g];vals.append([sum(aa),len(aa),sum(bb),len(bb)])
 v=np.asarray(vals,float);draw=np.random.default_rng(SEED).integers(len(v),size=(DRAWS,len(v)));z=v[draw].sum(1);valid=(z[:,1]>0)&(z[:,3]>0);delta=z[valid,2]/z[valid,3]-z[valid,0]/z[valid,1]
 c=np.quantile(delta,[.025,.975]).tolist() if len(games)>=2 else None
 return dict(n_before=len(a),n_after=len(b),hit_before=float(np.mean([r['y'] for r in a])),hit_after=float(np.mean([r['y'] for r in b])),hit_delta_ci95=c,games=len(games),dates=sorted({r['date'] for r in rows}),pass_hit=bool(c and c[0]>=0))

def inventory():
 out={}
 for path in sorted((ROOT/'data').glob('*.db')):
  try:
   c=ro(path);tables=[r[0] for r in c.execute("select name from sqlite_master where type='table'")];interesting=[t for t in tables if any(s in t.lower() for s in ('pick','accur','forecast','grade','track'))]
   out[str(path.relative_to(ROOT))]={t:c.execute('select count(*) from "'+t.replace('"','""')+'"').fetchone()[0] for t in interesting};c.close()
  except sqlite3.Error as e:out[str(path.relative_to(ROOT))]=str(e)
 out['projection_v4']={}
 for st in ('sog','points'):
  d=pd.read_pickle(ROOT/f'data/projection_cache/nhl_{st}_scored.pkl');out['projection_v4'][st]=dict(n=len(d),games=int(d.gid.nunique()),dates=int(d.date.nunique()),first=str(d.date.min()),last=str(d.date.max()))
 c=ro(ROOT/'data/master.db')
 out['nhl_pick_log_stat_side']=[dict(r) for r in c.execute("select market,selection,count(*) n,sum(result in ('win','loss')) graded,sum(model_prob is not null) model_present from pick_log where league='nhl' group by market,selection")]
 c.close()
 panel=json.loads((ROOT/'research/loop_runs/fix_2026-10-29/F3_panel.json').read_text())
 out['unsupported_stat_saved_panel']={st:dict(Counter(r.get('side') for r in panel if r.get('league')=='nhl' and r.get('stat')==st)) for st in ('goals','assists','saves','blocks','blocked_shots')}
 out['accuracy_files']=[str(p.relative_to(ROOT)) for p in (ROOT/'models/accuracy').glob('*.py')]
 out['iteration_nhl_files']=[str(p.relative_to(ROOT)) for p in (ROOT/'data/iteration').glob('*nhl*.json')]
 out['postmortem_files']=[str(p.relative_to(ROOT)) for p in (ROOT/'research/postmortems/final_2026-10-29_work').glob('*.json*')]
 return out

class Context:
 def __init__(self):
  c=ro(ROOT/'data/snapshots.db');pairs=defaultdict(dict);self.lines=defaultdict(list);self.audit={}
  for raw in c.execute("select * from line_snapshot where league='nhl' and market in ('TOTAL','SPREAD') and source not like '%Kalshi%'"):
   v=dict(raw)
   if v['line'] is None or v['price'] is None:continue
   if v['source_updated_at'] and dt(v['source_updated_at'])>dt(v['fetched_at']):continue
   pairs[(str(v['event_id']),v['market'],v['source'],v['fetched_at'],abs(v['line']) if v['market']=='SPREAD' else v['line'])][v['selection']]=v
  for (eid,market,source,time,line),p in pairs.items():
   need=('over','under') if market=='TOTAL' else ('home','away')
   if not all(k in p for k in need):continue
   if market=='SPREAD' and p['home']['line']!=-p['away']['line']:continue
   value=line if market=='TOTAL' else p['home']['line']
   self.lines[(eid,market)].append((time,source,value))
  self.audit['paired_game_line_receipts']=sum(len(v) for v in self.lines.values())
  self.audit['goalie_status_counts']=[dict(r) for r in c.execute("select status,count(*) n,sum(goalie!='') named,sum(backup is not null) backup_known from goalie_snapshot where league='nhl' group by status")]
  self.audit['lineup_status_counts']=[dict(r) for r in c.execute("select status,count(*) n from lineup_snapshot where league='nhl' group by status")]
  self.audit['injury_status_counts']=[dict(r) for r in c.execute("select status,count(*) n from injury_snapshot where league='nhl' group by status")]
  c.close()
 def value(self,r,market):
  latest={}
  for time,source,value in sorted(self.lines.get((str(r['event_id']),market),[])):
   if dt(time)<dt(r['capture']) and day(time)==r['date']:latest[source]=value
  if not latest:return None
  counts=Counter(latest.values());peak=max(counts.values());return float(np.median([x for x,n in counts.items() if n==peak]))
 def add(self,r,home):
  sign=1 if r['side']=='over' else -1
  total=self.value(r,'TOTAL');spread=self.value(r,'SPREAD')
  if total is not None and total>0:r['x']['game_total']=float(sign*np.clip(math.log(total/6),-1,1));r['context_total']=total
  if spread is not None:r['x']['spread']=float(sign*np.clip((-spread if r['team']==home else spread)/1.5,-1,1));r['context_home_spread']=spread


def archive(ph,th,schedule):
 """Older seasons remain separately labeled; never pooled into live calibration."""
 rows=[];excluded=Counter()
 for stat,short in [('shots_on_goal','sog'),('points','points')]:
  df=pd.read_pickle(ROOT/f'data/projection_cache/nhl_{short}_scored.pkl')
  for i,v in enumerate(df.to_dict('records')):
   gid=str(v['gid']);h=ph.get(norm_name(v['player']),[])
   own=next((x for x in h if x['gid']==gid),None)
   if not own:excluded['no_native_identity']+=1;continue
   for side in ('over','under'):
    r=dict(id=f'archive:{short}:{i}:{side}',date=own['date'],capture=own['start'],graded=(dt(own['start'])+timedelta(hours=6)).isoformat(),stat=stat,side=side,line=float(v['line']),player=v['player'],team=own['team'],mu=float(v['mu']),event='native:'+gid,base=float(v['C1']) if side=='over' else 1-float(v['C1']),y=int(v['y']) if side=='over' else 1-int(v['y']),panel='archive_C1_surrogate')
    if reserved(r):excluded['A_points_less_0.5']+=1;continue
    r['x']=features(h,th.get(own['opp'],[]),r);rows.append(r)
 train=[r for r in rows if r['date']<'2025-07-01'];test=[r for r in rows if r['date']>='2025-07-01'];fits=[];results={}
 for k in FEATURES:
  for r in test:r[k]=r['base']
  for stat in PRIOR:
   tr=[r for r in train if r['stat']==stat and r['x'][k] is not None]
   if len(tr)<25 or len({r['event'] for r in tr})<5:continue
   b=fit(tr,k);fits.append(dict(feature=k,stat=stat,beta=b,n=len(tr),max_train_date=max(r['date'] for r in tr)))
   for r in test:
    if r['stat']==stat and r['x'][k] is not None:r[k]=float(np.clip(expit(logit(np.clip(r['base'],1e-6,1-1e-6))+b*r['x'][k]),max(.001,r['base']-.05),min(.999,r['base']+.05)))
  affected=[r for r in test if abs(r[k]-r['base'])>1e-12]
  res=score(affected,k);res['by_stat_side']={f'{stat}|{side}':score([r for r in affected if r['stat']==stat and r['side']==side],k) for stat in PRIOR for side in ('over','under')}
  res['selection']=selection(test,k);res['promoted']=False;res['current_live_model_certified']=False;results[k]=res
 for name,obj in [('C_ARCHIVE_RESULTS.json',results),('C_ARCHIVE_FITS.json',fits),('C_ARCHIVE_PREDICTIONS.json',test)]:
  (RUN/name).write_text(json.dumps(obj,indent=1,allow_nan=False,default=str)+'\n')
 return dict(n_train=len(train),n_test=len(test),games_test=len({r['event'] for r in test}),dates_test=len({r['date'] for r in test}),exclusions=dict(excluded))


def main():
 ph,th,schedule,ba=boxes();pan=json.loads((ROOT/'research/loop_runs/fix_2026-10-29/F3_panel.json').read_text());rows=[];excluded=Counter()
 c=ro(ROOT/'data/master.db');events={str(r['event_id']):dict(r) for r in c.execute("select * from events where league='nhl'")};c.close()
 context=Context()
 aliases={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','WSH':'WSH','UTAH':'UTA','MON':'MTL'}
 for v in pan:
  if v.get('league')!='nhl' or v.get('stat') not in PRIOR or v.get('side') not in ('over','under'):continue
  if reserved(v):excluded['A_points_less_0.5']+=1;continue
  if not v.get('capture'):excluded['no_capture']+=1;continue
  r=dict(v);h=ph.get(norm_name(r['player']),[]);hh=prior(h,r['date'],r['capture'])
  e=events.get(str(r.get('event_id')),{});home=aliases.get(e.get('home_abbr'),e.get('home_abbr'));away=aliases.get(e.get('away_abbr'),e.get('away_abbr'))
  team=hh[-1]['team'] if hh else None
  if team not in (home,away):excluded['prior_team_not_event_participant']+=1;continue
  r.update(team=team,opponent=away if team==home else home)
  r['x']=features(h,th.get(r['opponent'],[]),r);context.add(r,home);r['source_panel']=r['panel'];rows.append(r)
 fits=[];results={}
 for panel in sorted({r['panel'] for r in rows}):
  rs=[r for r in rows if r['panel']==panel];fits+=walk(rs)
  test=[r for r in rs if not r.get('descriptive_only')]
  for k in FEATURES:
   aff=[r for r in test if abs(r[k]-r['base'])>1e-12]
   res=score(aff,k);res['eligible_test_n']=len(test);res['feature_available_test_n']=sum(r['x'][k] is not None for r in test);res['selection']=selection([r for r in test if r['date'] in {a['date'] for a in aff}],k)
   res['by_stat_side']={f'{st}|{side}':score([r for r in aff if r['stat']==st and r['side']==side],k) for st in PRIOR for side in ('over','under')}
   res['by_date']={d:score([r for r in aff if r['date']==d],k) for d in sorted({r['date'] for r in aff})}
   # Recovered served v3 distributions + their historical presentation transforms
   # are not fully retained. Chronological Honest replay is strongest diagnostic,
   # not a provenance certificate for raw Model in the user-specified list.
   res['current_live_model_certified']=False
   res['promoted']=False
   results[panel+'|'+k]=res
 # Specific Oct29 SOG big-gap diagnostic; threshold fixed in existing F1 under8.
 gap=[r for r in rows if r['panel']=='dabble' and r['date']=='2026-10-29' and r['stat']=='shots_on_goal' and r['side']=='under' and r.get('nv') is not None and r['p']-r['nv']>=.08]
 gap_result={k:score(gap,k) for k in FEATURES}
 inv=inventory();inv['context']=context.audit;inv['archive']=archive(ph,th,schedule);inv.update(boxes=ba,exclusions=dict(excluded),panel_rows=dict(Counter(r['panel'] for r in rows)),A_summary_present=(RUN/'A_SUMMARY.md').exists())
 for name,obj in [('C_RESULTS.json',results),('C_FITS.json',fits),('C_PREDICTIONS.json',rows),('C_INVENTORY.json',inv),('C_OCT29_GAP.json',gap_result)]:
  (RUN/name).write_text(json.dumps(obj,indent=1,allow_nan=False,default=str)+'\n')
 print(json.dumps({k:{a:v.get(a) for a in ('n','games','gain','ci95','promoted')} for k,v in results.items() if k.startswith('dabble|')},indent=1))
if __name__=='__main__':main()
