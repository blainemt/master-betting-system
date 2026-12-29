#!/usr/bin/env python3
"""Quantify sensitivity of saved Q4 replay counts to tied-clock prefix endpoint."""
import collections, csv, datetime, gzip, json
from pathlib import Path
from scipy.stats import poisson

root = Path('research/model_continuous')
def seconds(c):
    a,b=c.split(':') if ':' in c else ('0',c)
    return 60*int(a)+float(b)
def contributions(e):
    out=collections.Counter(); ids=e.get('ath') or []; text=e.get('x') or ''; typ=e.get('t') or ''
    if ids:
        p=str(ids[0]); lower=text.lower()
        if ' makes ' in text:
            out[p,'pts'] += 1 if 'free throw' in lower else 3 if 'three point' in lower or 'three pointer' in lower else 2
            if 'free throw' not in lower and ('three point' in lower or 'three pointer' in lower): out[p,'tpm'] += 1
            if ' assists)' in text and len(ids)>=2: out[str(ids[1]),'ast'] += 1
        if typ in ('Defensive Rebound','Offensive Rebound') and ' rebound' in lower: out[p,'reb'] += 1
    return out

deltas={}; verified_games=0
# Only game identifiers from replay; no November 29 live ticket data.
games=set()
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
    for r in csv.DictReader(f): games.add(r['gid'])
for gid in sorted(games):
    plays=json.loads((Path('data/nba_factors/summary_slim')/f'{gid}.json').read_text())['plays']
    i=next(i for i,e in enumerate(plays) if e['p']==4 and 0<seconds(e['c'])<=360)
    base=plays[i]; matched=[j for j in range(i+1,len(plays)) if plays[j]['p']==4 and seconds(plays[j]['c'])==seconds(base['c'])]
    delta=collections.Counter()
    for j in matched: delta.update(contributions(plays[j]))
    # The original replay enforces monotonic clocks: all tied events must be contiguous.
    if matched: assert matched==list(range(i+1,max(matched)+1))
    pre=collections.Counter(); post=collections.Counter()
    for j,e in enumerate(plays[:(max(matched)+1 if matched else i+1)]):
        post.update(contributions(e))
        if j<=i: pre.update(contributions(e))
    assert post-pre==delta
    verified_games+=1; deltas[gid]=delta

counts=collections.Counter(); by_market=collections.Counter(); affected_games=set(); max_clock=0.; max_ignore=0.
with gzip.open(root/'round_125/live_clock_rows.csv.gz','rt',newline='') as f:
    for r in csv.DictReader(f):
        if r['bucket']!='Q4_last6': continue
        counts['q4_rows']+=1
        markets=('pts','reb','ast') if r['market']=='pra' else (r['market'],)
        delta=sum(deltas[r['gid']][r['pid'],m] for m in markets)
        if not delta: continue
        counts['affected_rows']+=1; by_market[r['market']]+=1; affected_games.add(r['gid'])
        old=int(r['current']); new=old+delta; k=int(r['threshold']); mean=float(r['pregame_mean']); remaining=float(r['remaining'])
        assert delta>0
        counts['newly_reached_threshold'] += old<k<=new
        def pp(mu,n): return 1.0 if n<=0 else float(poisson.sf(n-1,mu))
        oldc=pp(mean*remaining/48,k-old); newc=pp(mean*remaining/48,k-new)
        oldi=1.0 if old>=k else min(1.,pp(mean,k)/pp(mean,old))
        newi=1.0 if new>=k else min(1.,pp(mean,k)/pp(mean,new))
        assert abs(oldc-float(r['p_clock']))<1e-9 and abs(oldi-float(r['p_ignore']))<1e-9
        max_clock=max(max_clock,abs(newc-oldc)); max_ignore=max(max_ignore,abs(newi-oldi))
out={'checked_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'games':len(games),'games_with_verified_prefix_deltas':verified_games,'q4_rows':counts['q4_rows'],'affected_rows':counts['affected_rows'],'affected_games':len(affected_games),'affected_by_market':dict(sorted(by_market.items())),'newly_reached_threshold_rows':counts['newly_reached_threshold'],'maximum_absolute_p_clock_change':max_clock,'maximum_absolute_p_ignore_change':max_ignore,'method':'Compare original Q4 event prefix with prefix including all subsequent events at same period and game clock; count changes use frozen round 125 parser. Full prefix subtraction verifies each game delta. Saved probabilities recalculated on affected rows to 1e-9. No outcomes used.','limitations':'Ordered events are available; neither endpoint is authenticated as corresponding to a live receipt. Not a price comparison or a new performance test.'}
(root/'round_149/clock_tie_impact.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
