#!/usr/bin/env python3
"""Paper-only recorded-rung PBP replay; run from repository root, never accesses live APIs."""
import collections, copy, csv, datetime as dt, gzip, hashlib, json, math, re, sys
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, poisson

OUT=Path('research/model_continuous/live_clock_pmf_fill_2026-11-29')
BASE=Path('data/paper_trial_2026-11-06_to_2026-12-05/days')
CUTOFF=dt.datetime.fromisoformat('2026-11-29T00:00:00-08:00')
MK={'KXNBAPTS':('player_points',0),'KXNBAREB':('player_rebounds',1),'KXNBAAST':('player_assists',2),'KXNBA3PT':('player_threes',3)}
BUCKETS=('Q1','Q2','Q3','Q4_last6')
COLS=['gid','date','pid','player','market','ticker','line','k','bucket','play_id','clock','remaining','current','final','y','mean','predictive_sd','pmf_mean','pmf_sd','family','rest_family','pregame_pmf_tail','pregame_moments_tail','p_ignore','p_clock','live_ask','ask_timestamp','wallclock','next_wallclock','game_end_wallclock','forecast_path','generated','features_asof','training_cutoff','model_version']
def stamp(s):
 try:
  v=dt.datetime.fromisoformat(str(s).replace('Z','+00:00'))
  return v if v.tzinfo else None
 except (ValueError,TypeError): return None

def strictly_before(v,start):
 if not v: return False
 # Date-only metadata does not establish a time on that date: require the entire UTC day before start.
 if re.fullmatch(r'\d{4}-\d{2}-\d{2}',str(v)):
  return dt.date.fromisoformat(v)<start.astimezone(dt.timezone.utc).date()
 t=stamp(v); return bool(t and t<start)

def secs(c):
 try:
  if ':' not in c: return float(c)
  a,b=c.split(':'); return 60*int(a)+float(b)
 except (ValueError,TypeError,AttributeError): return None

def discrepancy(a,b):
 d=abs(a-b); return d>0.2 or (d/abs(a)>0.05 if a else d>0)

def tail(mu,sd,k):
 if k<=0: return 1.0
 if mu<=0: return 0.0
 if sd*sd<=mu: return float(poisson.sf(k-1,mu))
 alpha=(sd*sd-mu)/(mu*mu); n=1/alpha
 return float(nbinom.sf(k-1,n,n/(n+mu)))
def remain_tail(mu,sd,remaining,k):
 if k<=0: return 1.0
 m=mu*remaining/48
 if m<=0: return 0.0
 if sd*sd<=mu: return float(poisson.sf(k-1,m))
 n=mu*mu/(sd*sd-mu)
 return float(nbinom.sf(k-1,n,n/(n+m)))

def metrics(rows):
 n=len(rows); result={'n':n,'n_games':len({r['gid'] for r in rows}),'n_dates':len({r['date'] for r in rows}),'n_ask':sum(bool(r['live_ask']) for r in rows)}
 keys=('hit_rate','mean_p_ignore','mean_p_clock','brier_ignore','brier_clock','brier_clock_minus_ignore','log_loss_ignore','log_loss_clock','log_loss_clock_minus_ignore')
 if not n: result.update({k:None for k in keys}); return result
 y=np.array([int(r['y']) for r in rows]); a=np.array([float(r['p_ignore']) for r in rows]); b=np.array([float(r['p_clock']) for r in rows])
 def loss(p):
  p=np.clip(p,.001,.999); return -(y*np.log(p)+(1-y)*np.log(1-p))
 ai=float(np.mean((a-y)**2)); bi=float(np.mean((b-y)**2)); al=float(np.mean(loss(a))); bl=float(np.mean(loss(b)))
 result.update(dict(zip(keys,[float(y.mean()),float(a.mean()),float(b.mean()),ai,bi,bi-ai,al,bl,bl-al])))
 return result

def slices(rows):
 unresolved=[r for r in rows if int(r['current'])<int(r['k'])]
 fox=[r for r in rows if int(r['current'])==0 and float(r['p_ignore'])>=.8]
 return {'all':rows,'current_ge_k':[r for r in rows if int(r['current'])>=int(r['k'])], 'unresolved':unresolved,'fox_current_zero_ignore_ge_080':fox,**{'unresolved_'+b:[r for r in unresolved if r['bucket']==b] for b in BUCKETS},**{'market_'+m:[r for r in rows if r['market']==m] for m,_ in MK.values()}}

def bootstrap(rows,rng):
 by=collections.defaultdict(list)
 for r in rows: by[r['gid']].append(r)
 if not by: return {'draws':2000,'brier_clock_minus_ignore_95':None,'log_loss_clock_minus_ignore_95':None}
 bs=[]; ls=[]
 for rr in by.values():
  y=np.array([int(r['y']) for r in rr]); a=np.array([float(r['p_ignore']) for r in rr]); b=np.array([float(r['p_clock']) for r in rr]); ac=np.clip(a,.001,.999); bc=np.clip(b,.001,.999)
  bs.append(float(np.sum((b-y)**2-(a-y)**2))); ls.append(float(np.sum(-y*np.log(bc)-(1-y)*np.log(1-bc)+y*np.log(ac)+(1-y)*np.log(1-ac))))
 ns=np.array([len(v) for v in by.values()]); bs=np.array(bs); ls=np.array(ls); ix=rng.integers(0,len(ns),size=(2000,len(ns))); den=ns[ix].sum(axis=1)
 return {'draws':2000,'brier_clock_minus_ignore_95':np.quantile(bs[ix].sum(axis=1)/den,[.025,.975]).tolist(),'log_loss_clock_minus_ignore_95':np.quantile(ls[ix].sum(axis=1)/den,[.025,.975]).tolist()}

def summary(rows):
 ss=slices(rows); rng=np.random.default_rng(20261129)
 return {'slices':{k:metrics(v) for k,v in ss.items()},'bootstrap_seed':20261129,'game_clustered_bootstrap':{k:bootstrap(ss[k],rng) for k in ('all','unresolved','fox_current_zero_ignore_ge_080')}}

def run():
 counts=collections.Counter({k:0 for k in ('game_excluded_prohibited_event','game_excluded_missing_start','game_excluded_start_at_or_after_cutoff','game_excluded_not_final','game_excluded_no_prestart_forecast','game_excluded_features_or_training_not_strictly_prestart','game_excluded_missing_snapshot','game_excluded_bad_pbp_clock_order','rung_ticker_k_mismatch','rung_invalid_line_or_ticker','rung_series_mismatch','rung_duplicate_conflict','rung_mean_mismatch','rung_sd_mismatch','rung_any_moment_mismatch','rung_invalid_market_moments')}); groups=collections.defaultdict(list)
 for path in sorted(BASE.glob('2026-11-*/candidates.json.gz')):
  day=path.parent.name
  if day>='2026-11-29': continue
  with gzip.open(path,'rt') as f: d=json.load(f)
  for c in d.get('candidates_included',[]):
   if c.get('league')!='nba' or c.get('market_family') not in {v[0] for v in MK.values()}: continue
   counts['candidate_sides']+=1; groups[(day,str(c.get('event_id')))].append(c)
 counts['candidate_game_dates']=len(groups); rows=[]; custody=[]; exclusions=[]; selected_game_ids=set()
 for (day,gid),cs in sorted(groups.items()):
  def drop(reason):
   counts['game_excluded_'+reason]+=1; exclusions.append({'date':day,'gid':gid,'reason':reason,'candidate_sides':len(cs)})
  if gid=='401910059': drop('prohibited_event'); continue
  path=Path(f'data/raw/nba_v2/summary/{gid}.json'); pbp_source='nba_v2_summary'
  if not path.exists():
   alt=Path(f'data/raw/grading/espn_nba_{gid}.json')
   if alt.exists():
    path=alt; pbp_source='raw_grading_espn_nba'
   else:
    drop('missing_raw_summary'); continue
  game=json.loads(path.read_text()); header=game.get('header',{}); comp=(header.get('competitions') or [{}])[0]; start=stamp(comp.get('date'))
  if not start: drop('missing_start'); continue
  if start>=CUTOFF: drop('start_at_or_after_cutoff'); continue
  if comp.get('status',{}).get('type',{}).get('name')!='STATUS_FINAL': drop('not_final'); continue
  if gid in selected_game_ids: drop('duplicate_game_date'); continue
  # Source preference depends only on generated time, not outcomes.
  forecast=None; source=None; attempts=[]
  for fp in [BASE/day/'forecasts_frozen'/f'nba_{day}.json',Path(f'data/predictions/nba_{day}.json')]:
   if not fp.exists(): attempts.append({'path':str(fp),'reason':'missing'}); continue
   pred=json.loads(fp.read_text()); gen=pred.get('generated')
   if not strictly_before(gen,start): attempts.append({'path':str(fp),'reason':'generated_missing_or_not_prestart','generated':gen}); continue
   forecast=pred; source=fp; break
  if forecast is None: drop('no_prestart_forecast'); exclusions[-1]['attempts']=attempts; continue
  players=forecast.get('players',{}); names=collections.defaultdict(list)
  for key,p in players.items():
   if str(p.get('event_id'))==gid and p.get('athlete_id'): names[key].append(p)
  # Resolve candidate names to a prediction player, then PBP strictly by athlete_id.
  linked=[]; times=[]; bad_metadata=False
  for c in cs:
   name=c.get('player_norm'); ps=names.get(name,[])
   if len(ps)!=1: counts['candidate_missing_or_ambiguous_prediction_player']+=1; continue
   p=ps[0]; market=p.get('markets',{}).get(c['market_family']);
   if not market or not isinstance(market.get('pmf'),list) or not market['pmf']: counts['candidate_missing_pmf']+=1; continue
   fa=market.get('features_asof'); tc=market.get('training_cutoff'); times.append((str(fa),str(tc)))
   if not strictly_before(fa,start) or not strictly_before(tc,start): bad_metadata=True
   linked.append((c,p,market))
  if bad_metadata: drop('features_or_training_not_strictly_prestart'); continue
  if not linked: drop('no_linked_candidate_pmf'); continue
  plays=game.get('plays',[]); current=collections.defaultdict(lambda:[0,0,0,0]); snaps={}; bad_clock=False; last_per=0; last_sec=None
  for i,e in enumerate(plays):
   per=e.get('period',{}).get('number'); sec=secs(e.get('clock',{}).get('displayValue'))
   if not isinstance(per,int) or sec is None or sec<0 or sec>(720 if per<=4 else 300) or per<last_per or (per==last_per and last_sec is not None and sec>last_sec+1e-9): bad_clock=True; break
   last_per=per; last_sec=sec
   typ=e.get('type',{}).get('text',''); text=e.get('text',''); ids=[str(x.get('athlete',{}).get('id','')) for x in e.get('participants',[])]
   if ids and ids[0]:
    pid=ids[0]
    if ' makes ' in text:
     if 'free throw' in text.lower(): current[pid][0]+=1
     elif 'three point' in text.lower() or 'three pointer' in text.lower(): current[pid][0]+=3; current[pid][3]+=1
     else: current[pid][0]+=2
     if ' assists)' in text and len(ids)>=2 and ids[1]: current[ids[1]][2]+=1
    if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in text.lower(): current[pid][1]+=1
   key=f'Q{per}' if per in (1,2,3) and typ=='End Period' else 'Q4_last6' if per==4 and 0<sec<=360 else None
   if key and key not in snaps: snaps[key]=(i,(4-per)*12+sec/60,copy.deepcopy(dict(current)))
  if bad_clock: drop('bad_pbp_clock_order'); continue
  if not all(b in snaps for b in BUCKETS): drop('missing_snapshot'); continue
  box={}; duplicate=False
  for team in game.get('boxscore',{}).get('players',[]):
   for stat in team.get('statistics',[]):
    labels=stat.get('labels',[])
    if not all(x in labels for x in ('MIN','PTS','REB','AST','3PT')): continue
    for a in stat.get('athletes',[]):
     pid=str(a.get('athlete',{}).get('id','')); vals=a.get('stats',[])
     if len(vals)!=len(labels): continue
     v=dict(zip(labels,vals))
     try:
      minutes=secs(v['MIN'])/60 if ':' in v['MIN'] else float(v['MIN'])
      if a.get('didNotPlay') or minutes<=0: continue
      finals=[int(v['PTS']),int(v['REB']),int(v['AST']),int(v['3PT'].split('-')[0])]
     except (ValueError,TypeError): continue
     if pid in box: duplicate=True
     box[pid]=finals
  if duplicate: drop('duplicate_box_athlete'); continue
  selected_game_ids.add(gid); counts['eligible_games']+=1
  custody.append({'pbp_source':pbp_source,'pbp_path':str(path),'pbp_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'pbp_mtime_pt':__import__('datetime').datetime.fromtimestamp(path.stat().st_mtime).astimezone().__str__(),'gid':gid,'date':day,'game_start':start.isoformat(),'generated':forecast.get('generated'),'features_asof':sorted(set(x[0] for x in times)),'training_cutoff':sorted(set(x[1] for x in times)),'model_version':forecast.get('model_version'),'source_path':str(source),'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'attempts_before_selected':attempts})
  unique={}
  for c,p,m in linked:
   series=c.get('series') or c['ticker'].split('-')[0]; market,j=MK.get(series,(None,None))
   if market!=c['market_family']: counts['rung_series_mismatch']+=1; continue
   try:
    line=float(c['line']); k=int(line+.5); suffix=int(c['ticker'].rsplit('-',1)[1]); assert k>=0
   except (ValueError,TypeError,KeyError,AssertionError): counts['rung_invalid_line_or_ticker']+=1; continue
   if k!=suffix: counts['rung_ticker_k_mismatch']+=1; continue
   pid=str(p['athlete_id']); key=(pid,market,k)
   if key in unique:
    if unique[key][0]['ticker']!=c['ticker'] or float(unique[key][0]['line'])!=line: counts['rung_duplicate_conflict']+=1
    else: counts['duplicate_candidate_side']+=1
    continue
   unique[key]=(c,p,m,j,line,k)
  counts['unique_rungs_before_player_checks']+=len(unique)
  for (pid,market,k),(c,p,m,j,line,k) in unique.items():
   if pid not in box: counts['rung_no_positive_minute_box']+=1; continue
   final=box[pid][j]; parsed=current[pid][j]
   if final!=parsed: counts['rung_pbp_box_mismatch_'+market]+=1; continue
   try:
    pmf=[float(x) for x in m['pmf']]; mu=float(m['mean']); sd=float(m['predictive_sd']); assert mu>=0 and sd>=0 and all(math.isfinite(x) and x>=0 for x in pmf) and math.isfinite(mu) and math.isfinite(sd) and 0.99<=sum(pmf)<=1.001
    pm=float(sum(i*x for i,x in enumerate(pmf))); psd=math.sqrt(max(0,sum((i-pm)**2*x for i,x in enumerate(pmf))))
   except (ValueError,TypeError,KeyError,AssertionError): counts['rung_invalid_market_moments']+=1; continue
   badmean=discrepancy(mu,pm); badsd=discrepancy(sd,psd)
   if badmean: counts['rung_mean_mismatch']+=1
   if badsd: counts['rung_sd_mismatch']+=1
   if badmean or badsd: counts['rung_any_moment_mismatch']+=1; continue
   pt=sum(pmf[k:]); mt=tail(mu,sd,k)
   for bucket in BUCKETS:
    idx,remaining,csnap=snaps[bucket]; cur=csnap.get(pid,[0,0,0,0])[j]; pcden=sum(pmf[int(cur):]) if cur>0 else 1.; pi=1. if cur>=k else pt/pcden if pcden>0 else 0.; pc=1. if cur>=k else remain_tail(mu,sd,remaining,k-cur)
    e=plays[idx]; nx=plays[idx+1] if idx+1<len(plays) else {}; end=plays[-1].get('wallclock','') if plays else ''
    rows.append(dict(gid=gid,date=day,pid=pid,player=p.get('display',''),market=market,ticker=c['ticker'],line=line,k=k,bucket=bucket,play_id=e.get('id',''),clock=e['clock']['displayValue'],remaining=remaining,current=cur,final=final,y=int(final>=k),mean=mu,predictive_sd=sd,pmf_mean=pm,pmf_sd=psd,family=m.get('family',''),rest_family='poisson' if sd*sd<=mu else 'negative_binomial',pregame_pmf_tail=pt,pregame_moments_tail=mt,p_ignore=pi,p_clock=pc,live_ask='',ask_timestamp='',wallclock=e.get('wallclock',''),next_wallclock=nx.get('wallclock',''),game_end_wallclock=end,forecast_path=str(source),generated=forecast.get('generated'),features_asof=m.get('features_asof'),training_cutoff=m.get('training_cutoff'),model_version=forecast.get('model_version')))
 counts['scored_unique_rungs']=len(rows)//4
 with gzip.open(OUT/'live_clock_pmf_rows.csv.gz','wt',newline='') as f:
  w=csv.DictWriter(f,fieldnames=COLS); w.writeheader(); w.writerows(rows)
 result=summary(rows); result.update({'status':'exposed_historical_diagnostic','counts':dict(counts),'excluded_games':exclusions,'pregame_custody':custody,'pregame_moments_vs_pmf_tail_mean_absolute_gap':float(np.mean([abs(r['pregame_pmf_tail']-r['pregame_moments_tail']) for r in rows])) if rows else None,'family_rows':dict(collections.Counter(r['family'] for r in rows)),'rest_family_rows':dict(collections.Counter(r['rest_family'] for r in rows)),'rung_source':'paper-trial candidates_included','quote_search':'Candidate asks and supplemental ladder captures are pregame; data/engine/quotes_nba.pkl contains bookmaker decimal odds with no Kalshi ticker; data/raw/market_v2 contains only archive marker. No eligible saved timestamped Kalshi live ask located. No assumptions about missing quotes.', 'spec_sha256':hashlib.sha256((OUT/'SPEC.md').read_bytes()).hexdigest()})
 (OUT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
 print(json.dumps({'counts':dict(counts),'all':result['slices']['all'],'fox':result['slices']['fox_current_zero_ignore_ge_080']},indent=2))

if __name__=='__main__': run()
