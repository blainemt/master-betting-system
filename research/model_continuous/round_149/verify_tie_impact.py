#!/usr/bin/env python3
"""Independent Q4 cumulative-stat endpoint check; never reads outcomes."""
import collections,csv,gzip,json,math
from pathlib import Path
from scipy.special import gammainc
root=Path('research/model_continuous'); rows=collections.defaultdict(list)
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
 for r in csv.DictReader(f):
  if r['bucket']=='Q4_last6': rows[r['gid']].append(r)
counts=collections.Counter(); markets=collections.Counter(); games=set(); maxima=[0.,0.]
for gid,rr in rows.items():
 plays=json.loads((Path('data/nba_factors/summary_slim')/(gid+'.json')).read_text())['plays']
 totals=collections.defaultdict(lambda:collections.Counter()); snap=None; end=None
 def clock(c):
  parts=str(c).split(':'); return float(parts[-1])+(60*int(parts[-2]) if len(parts)>1 else 0)
 for e in plays:
  if snap is not None and (e['p']!=4 or clock(e['c'])!=snap): break
  ids=e.get('ath') or []; desc=e.get('x') or ''; low=desc.lower()
  if ids:
   player=str(ids[0]); m=totals[player]
   if ' makes ' in desc:
    three=('three point' in low or 'three pointer' in low) and 'free throw' not in low
    m['pts']+=1 if 'free throw' in low else 3 if three else 2
    m['tpm']+=int(three)
    if ' assists)' in desc and len(ids)>1: totals[str(ids[1])]['ast']+=1
   if e.get('t') in ('Defensive Rebound','Offensive Rebound') and ' rebound' in low: m['reb']+=1
  if snap is None and e['p']==4 and 0<clock(e['c'])<=360: snap=clock(e['c'])
 assert snap is not None
 for r in rr:
  counts['q4_rows']+=1; m=totals[r['pid']]; new=m['pts']+m['reb']+m['ast'] if r['market']=='pra' else m[r['market']]
  old=int(r['current']); assert new>=old
  if new==old: continue
  counts['affected_rows']+=1; games.add(gid); markets[r['market']]+=1
  k=int(r['threshold']); counts['newly_reached_threshold_rows']+=int(old<k<=new)
  mean=float(r['pregame_mean']); rem=float(r['remaining'])
  def survival(mu,n): return 1. if n<=0 else float(gammainc(n,mu))
  c=survival(mean*rem/48,k-new)
  i=1. if new>=k else min(1.,survival(mean,k)/survival(mean,new))
  maxima[0]=max(maxima[0],abs(c-float(r['p_clock']))); maxima[1]=max(maxima[1],abs(i-float(r['p_ignore'])))
expected=json.loads((root/'round_149/clock_tie_impact.json').read_text())
assert len(rows)==expected['games'] and len(games)==expected['affected_games']
for key in ('q4_rows','affected_rows','newly_reached_threshold_rows'): assert counts[key]==expected[key]
assert dict(markets)==expected['affected_by_market']
assert abs(maxima[0]-expected['maximum_absolute_p_clock_change'])<1e-9 and abs(maxima[1]-expected['maximum_absolute_p_ignore_change'])<1e-9
out={'verified_games':len(rows),'affected_games':len(games),**dict(counts),'affected_by_market':dict(markets),'maximum_absolute_p_clock_change':maxima[0],'maximum_absolute_p_ignore_change':maxima[1],'method':'Independently reconstruct each Q4 player total through the last tied event, compare with saved original current count and recompute probabilities via incomplete gamma; outcomes unused.'}
(root/'round_149/clock_tie_verification.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out,indent=2))
