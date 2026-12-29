#!/usr/bin/env python3
"""Independent CSV metrics, source custody, and game-prefix audit."""
import collections, csv, datetime as dt, gzip, hashlib, json, math, re
from pathlib import Path
import numpy as np
from scipy.stats import poisson, nbinom
P=Path('research/model_continuous/live_clock_pmf_2026-11-29')
BASE=Path('data/paper_trial_2026-11-06_to_2026-12-05/days')
R=json.loads((P/'results.json').read_text())
with gzip.open(P/'live_clock_pmf_rows.csv.gz','rt') as f: rows=list(csv.DictReader(f))
fail=[]
def check(ok,what):
 if not ok and len(fail)<100: fail.append(what)
def time(s):
 try:
  x=dt.datetime.fromisoformat(s.replace('Z','+00:00')); return x if x.tzinfo else None
 except (ValueError,AttributeError): return None
def before(s,start):
 if not s: return False
 if re.fullmatch(r'\d{4}-\d{2}-\d{2}',s): return dt.date.fromisoformat(s)<start.astimezone(dt.timezone.utc).date()
 t=time(s); return t is not None and t<start
def near(a,b): return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-10)
def metrics(rs):
 n=len(rs); out={'n':n,'n_games':len(set(r['gid'] for r in rs)),'n_dates':len(set(r['date'] for r in rs)),'n_ask':sum(bool(r['live_ask']) for r in rs)}
 labels=('hit_rate','mean_p_ignore','mean_p_clock','brier_ignore','brier_clock','brier_clock_minus_ignore','log_loss_ignore','log_loss_clock','log_loss_clock_minus_ignore')
 if not n: out.update({x:None for x in labels}); return out
 totals=[0.]*7
 for r in rs:
  y=int(r['y']); a=float(r['p_ignore']); b=float(r['p_clock']); ac=min(.999,max(.001,a)); bc=min(.999,max(.001,b))
  for i,v in enumerate((y,a,b,(a-y)**2,(b-y)**2,-math.log(ac if y else 1-ac),-math.log(bc if y else 1-bc))): totals[i]+=v
 h,ai,bi,ab,bb,al,bl=[x/n for x in totals]
 out.update(dict(zip(labels,(h,ai,bi,ab,bb,bb-ab,al,bl,bl-al)))); return out
cells={'all':rows,'current_ge_k':[r for r in rows if int(r['current'])>=int(r['k'])], 'unresolved':[r for r in rows if int(r['current'])<int(r['k'])], 'fox_current_zero_ignore_ge_080':[r for r in rows if int(r['current'])==0 and float(r['p_ignore'])>=.8]}
for b in ('Q1','Q2','Q3','Q4_last6'): cells['unresolved_'+b]=[r for r in cells['unresolved'] if r['bucket']==b]
for m in ('player_points','player_rebounds','player_assists','player_threes'): cells['market_'+m]=[r for r in rows if r['market']==m]
computed={k:metrics(v) for k,v in cells.items()}
for k,v in computed.items():
 for label,val in v.items():
  ref=R['slices'][k][label]; check((val is None and ref is None) or (val is not None and ref is not None and near(val,ref)),f'metric {k}.{label}: {val} != {ref}')
# Recompute cluster bootstrap from CSV using independent row-level loss arithmetic.
rng=np.random.default_rng(20261129); boot={}
for cell in ('all','unresolved','fox_current_zero_ignore_ge_080'):
 clusters=collections.defaultdict(list)
 for r in cells[cell]: clusters[r['gid']].append(r)
 if not clusters: boot[cell]={'draws':2000,'brier_clock_minus_ignore_95':None,'log_loss_clock_minus_ignore_95':None}; continue
 vals=[]
 for rs in clusters.values():
  bd=ld=0.
  for r in rs:
   y=int(r['y']); a=float(r['p_ignore']); b=float(r['p_clock']); ac=min(.999,max(.001,a)); bc=min(.999,max(.001,b)); bd+=(b-y)**2-(a-y)**2; ld+=-math.log(bc if y else 1-bc)+math.log(ac if y else 1-ac)
  vals.append((len(rs),bd,ld))
 arr=np.array(vals); ix=rng.integers(0,len(arr),size=(2000,len(arr))); sample=arr[ix].sum(axis=1)
 boot[cell]={'draws':2000,'brier_clock_minus_ignore_95':np.quantile(sample[:,1]/sample[:,0],[.025,.975]).tolist(),'log_loss_clock_minus_ignore_95':np.quantile(sample[:,2]/sample[:,0],[.025,.975]).tolist()}
 for field in ('brier_clock_minus_ignore_95','log_loss_clock_minus_ignore_95'):
  for a,b in zip(boot[cell][field],R['game_clustered_bootstrap'][cell][field]): check(near(a,b),'bootstrap '+cell+' '+field)

r_by_game=collections.defaultdict(list)
for r in rows:r_by_game[r['gid']].append(r)
check(len(r_by_game)==len(R['pregame_custody']),'custody game count')
seen=set(); leak_checks=[]; maps={'player_points':0,'player_rebounds':1,'player_assists':2,'player_threes':3}
for g in R['pregame_custody']:
 gid=g['gid']; day=g['date']; game=json.loads(Path('data/raw/nba_v2/summary/'+gid+'.json').read_text()); comp=game['header']['competitions'][0]; start=time(comp['date']); path=Path(g['source_path']); pred=json.loads(path.read_text())
 check(start is not None and start<dt.datetime.fromisoformat('2026-11-29T00:00:00-08:00') and gid!='401910059' and day<'2026-11-29','cutoff '+gid)
 check(comp['status']['type']['name']=='STATUS_FINAL','status '+gid)
 check(hashlib.sha256(path.read_bytes()).hexdigest()==g['sha256'],'forecast hash '+gid)
 check(pred['generated']==g['generated'] and before(pred['generated'],start),'generated '+gid)
 frozen=BASE/day/'forecasts_frozen'/('nba_'+day+'.json')
 if path!=frozen and frozen.exists(): check(not before(json.loads(frozen.read_text()).get('generated'),start),'forecast preference '+gid)
 with gzip.open(BASE/day/'candidates.json.gz','rt') as f:candidates=json.load(f)['candidates_included']
 valid={(c['ticker'],str(c['event_id']),c['market_family'],float(c['line']),c['player_norm']) for c in candidates if c.get('league')=='nba' and c.get('market_family') in maps}
 pp={(str(v.get('event_id')),str(v.get('athlete_id'))):v for v in pred['players'].values()}
 # Independently reconstruct all prefix state and final box for each included player.
 plays=game['plays']; current=collections.defaultdict(lambda:[0,0,0,0]); snaps={}
 for i,e in enumerate(plays):
  t=e.get('text',''); ids=[str(z.get('athlete',{}).get('id','')) for z in e.get('participants',[])]; typ=e.get('type',{}).get('text',''); per=e.get('period',{}).get('number'); clk=e.get('clock',{}).get('displayValue','')
  try: sec=sum(float(z)*60**j for j,z in enumerate(reversed(clk.split(':'))))
  except (ValueError,AttributeError): continue
  if ids and ids[0]:
   if ' makes ' in t:
    points=1 if 'free throw' in t.lower() else 3 if ('three point' in t.lower() or 'three pointer' in t.lower()) else 2
    current[ids[0]][0]+=points
    if points==3: current[ids[0]][3]+=1
    if ' assists)' in t and len(ids)>1: current[ids[1]][2]+=1
   if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in t.lower():current[ids[0]][1]+=1
  name=('Q'+str(per)) if per in (1,2,3) and typ=='End Period' else 'Q4_last6' if per==4 and 0<sec<=360 else None
  if name and name not in snaps: snaps[name]=(str(e.get('id','')), (4-per)*12+sec/60,{k:tuple(v) for k,v in current.items()})
 box={}
 for team in game['boxscore']['players']:
  for block in team['statistics']:
   labels=block['labels']
   for a in block['athletes']:
    if len(a.get('stats',[]))!=len(labels): continue
    v=dict(zip(labels,a['stats']))
    try:
     minute=v['MIN']; minutes=sum(float(z)*60**j for j,z in enumerate(reversed(minute.split(':')))) if ':' in minute else float(minute)*60
     if minutes<=0 or a.get('didNotPlay'):continue
     box[str(a['athlete']['id'])]=[int(v['PTS']),int(v['REB']),int(v['AST']),int(v['3PT'].split('-')[0])]
    except (KeyError,ValueError):continue
 for r in r_by_game[gid]:
  pid=r['pid']; market=r['market']; k=int(r['k']); j=maps[market]; cur=int(r['current']); y=int(r['y']); bucket=r['bucket']; key=(gid,pid,market,k,bucket)
  check(key not in seen,'duplicate '+str(key)); seen.add(key)
  player=pp.get((gid,pid)); check(player is not None,'missing prediction '+str(key))
  if not player:continue
  m=player['markets'][market]; q=m['pmf']; mu=m['mean']; sd=m['predictive_sd']; pm=sum(i*v for i,v in enumerate(q)); psd=math.sqrt(sum((i-pm)**2*v for i,v in enumerate(q)))
  check((r['ticker'],gid,market,float(r['line']),next((name for name,p in pred['players'].items() if p is player),'')) in valid,'candidate source '+str(key))
  check(int(float(r['line'])+.5)==k==int(r['ticker'].split('-')[-1]),'ticker k '+str(key))
  check(before(m.get('features_asof'),start) and before(m.get('training_cutoff'),start) and r['features_asof']==m['features_asof'] and r['training_cutoff']==m['training_cutoff'],'feature cutoff '+str(key))
  check(near(mu,r['mean']) and near(sd,r['predictive_sd']) and near(pm,r['pmf_mean']) and near(psd,r['pmf_sd']) and abs(mu-pm)<=.2 and (abs(mu-pm)<=.05*abs(mu) if mu else mu==pm) and abs(sd-psd)<=.2 and (abs(sd-psd)<=.05*abs(sd) if sd else sd==psd),'moments '+str(key))
  check(bucket in snaps and r['play_id']==snaps[bucket][0] and near(r['remaining'],snaps[bucket][1]) and cur==snaps[bucket][2].get(pid,(0,0,0,0))[j],'prefix '+str(key))
  check(pid in box and box[pid][j]==current[pid][j]==int(r['final']) and y==int(box[pid][j]>=k),'box outcome '+str(key))
  pre=sum(q[k:]); den=sum(q[cur:]) if cur>0 else 1.; pi=1. if cur>=k else pre/den if den>0 else 0.
  if mu<=0: mt=0. if k>0 else 1.
  elif sd**2<=mu: mt=float(poisson.sf(k-1,mu))
  else:
   size=mu**2/(sd**2-mu); mt=float(nbinom.sf(k-1,size,size/(size+mu)))
  check(near(pre,r['pregame_pmf_tail']) and near(mt,r['pregame_moments_tail']) and r['family']==m['family'],'pregame tail '+str(key))
  rem=mu*float(r['remaining'])/48
  if cur>=k: pc=1.
  elif rem<=0: pc=0.
  elif sd**2<=mu: pc=poisson.sf(k-cur-1,rem)
  else:
   size=mu**2/(sd**2-mu); pc=nbinom.sf(k-cur-1,size,size/(size+rem))
  check(near(pi,r['p_ignore']) and near(pc,r['p_clock']),'probability '+str(key))
  check(not r['live_ask'] and not r['ask_timestamp'],'unexpected ask '+str(key))
 leak_checks.append({'gid':gid,'source_path':str(path),'generated_prestart':before(pred['generated'],start),'feature_and_training_prestart_for_all_scored_rows':all(before(r['features_asof'],start) and before(r['training_cutoff'],start) for r in r_by_game[gid]),'game_final_and_before_cutoff':comp['status']['type']['name']=='STATUS_FINAL' and start<dt.datetime.fromisoformat('2026-11-29T00:00:00-08:00'),'checked_rows':len(r_by_game[gid])})
check(len(rows)==len(seen),'row keys uniqueness')
gap=sum(abs(float(r['pregame_pmf_tail'])-float(r['pregame_moments_tail'])) for r in rows)/len(rows) if rows else None
check(gap is None or near(gap,R['pregame_moments_vs_pmf_tail_mean_absolute_gap']),'tail gap')
import make_report
check((P/'REPORT.md').read_text()==make_report.render(),'report differs from verified results')
V={'report_matches_verified_results':(P/'REPORT.md').read_text()==make_report.render(),'report_sha256':hashlib.sha256((P/'REPORT.md').read_bytes()).hexdigest(),'passed':not fail,'failures':fail,'method':'Independent scalar CSV loss recomputation and clustered bootstrap; source forecast hashes, custody timestamps, candidate membership, raw PBP snapshots and final box independently checked for every CSV row.','csv_sha256':hashlib.sha256((P/'live_clock_pmf_rows.csv.gz').read_bytes()).hexdigest(),'spec_sha256':hashlib.sha256((P/'SPEC.md').read_bytes()).hexdigest(),'metrics':computed,'game_clustered_bootstrap':boot,'leak_checks':leak_checks,'rows_checked':len(rows),'unique_keys_checked':len(seen),'pregame_moments_vs_pmf_tail_mean_absolute_gap':gap}
(P/'verification.json').write_text(json.dumps(V,indent=2,sort_keys=True)+'\n')
print(json.dumps({'passed':V['passed'],'rows':len(rows),'games':len(leak_checks),'failures':fail[:10]},indent=2))
if fail:raise SystemExit(1)
