#!/usr/bin/env python3
"""Independent source, selection and score arithmetic checks; read only."""
import gzip,hashlib,json,math,sys
from collections import defaultdict,Counter
from pathlib import Path
R=Path(__file__).resolve().parents[3];O=Path(__file__).resolve().parent
sys.path[:0]=[str(R),str(R/'data/paper_trial_2026-11-06_to_2026-12-05')]
import _single_game_dp_v1 as dp
sel=json.loads((O/'selections.json').read_text());res=json.loads((O/'results.json').read_text())
for f,h in sel['inputs_sha256'].items():assert hashlib.sha256((R/f).read_bytes()).hexdigest()==h, f
assert res['input_hashes']==sel['inputs_sha256']
raw={'off':[],'on':[]};tc=Counter();fully=Counter();wins=Counter();missing=Counter()
for day,variants in sel['days'].items():
 folder=R/'data/paper_trial_2026-11-06_to_2026-12-05/days'/day
 with gzip.open(folder/'candidates.json.gz','rt') as f:pool=json.load(f)['candidates_included']
 lookup=defaultdict(list)
 for c in pool:lookup[(c['ticker'],c['side'])].append(c)
 with gzip.open(sorted(folder.glob('leg_grades_*.json.gz'))[-1],'rt') as f:grades=json.load(f)
 gl=defaultdict(set)
 for g in grades:gl[(g['ticker'],g['side'])].add(g['grade'])
 for mode,plans in variants.items():
  used_games=set()
  for t in plans.values():
   if t['status']!='paper_ticket':continue
   tc[mode]+=1;legs=t['legs'];games={x['event_id'] for x in legs};assert not games&used_games;used_games|=games
   assert len({dp.group_key(x) for x in legs})==len(legs)
   assert dp.mult_after(legs)>=t['target_multiple']
   ticket_grades=[]
   for c in legs:
    assert c['inclusion']=='include' and c['model_p']>c['ask'] and c['model_p']<.99 and c['model_p']-c['ask']<.08 and c['model_p']>=.75 and c['ask']>=.75
    matches=lookup[(c['ticker'],c['side'])]
    assert any(x['ask']==c['ask'] and x['model_p']==c['raw_p'] and x['event_id']==c['event_id'] for x in matches)
    q=c['raw_p'];a=c['ask']
    if mode=='on' and c['league'] in ('nba','nhl') and c['market'].startswith('PROP:'):
     if q>=.95:q=a
     elif not (c['league']=='nhl' and c['market']=='PROP:player_points' and c['side']=='no'):
      w={'nba':.13,'nhl':.35}[c['league']];q=w*q+(1-w)*a
    assert abs(q-c['model_p'])<1e-12
    gs=gl[(c['ticker'],c['side'])]
    grade='missing' if not gs else 'ambiguous' if len(gs)>1 else next(iter(gs));missing[mode+':'+grade]+=1;ticket_grades.append(grade)
    if grade in ('win','loss'):raw[mode].append(dict(date=day,ticker=c['ticker'],side=c['side'],league=c['league'],game=str(c['event_id']),market=c['market'],p=c['model_p'],a=a,y=int(grade=='win')))
   if all(x in ('win','loss') for x in ticket_grades):
    fully[mode]+=1;wins[mode]+=all(x=='win' for x in ticket_grades)
assert dict(missing)==res['join_states']
keys=lambda r:(r['date'],r['ticker'],r['side'])
sets={m:{keys(r) for r in rr} for m,rr in raw.items()}; common=sets['off']&sets['on'];union=sets['off']|sets['on']
assert [len(sets['off']),len(sets['on']),len(common),len(union)]==[res['unique'][k] for k in ('off','on','intersection','union')]
assert len({(r['date'],r['league'],r['game']) for rr in raw.values() for r in rr})==res['unique']['games']
assert len({r['date'] for rr in raw.values() for r in rr})==res['unique']['dates']
for mode in ('off','on'):
 assert tc[mode]==res['ticket_summary'][mode]['tickets']
 assert fully[mode]==res['ticket_summary'][mode]['fully_graded'] and wins[mode]==res['ticket_summary'][mode]['wins']
 for sport in ('nba','nhl','nfl'):
  rows=[r for r in raw[mode] if r['league']==sport and r['market'].startswith('PROP:')]
  subsets={'all_selected':rows,'common':[r for r in rows if keys(r) in common]}
  if sport=='nhl':subsets['points_no']=[r for r in rows if r['market']=='PROP:player_points' and r['side']=='no']
  for name,rr in subsets.items():
   z=res['cohort'][mode][sport][name];assert len(rr)==z['n'];assert len({r['date'] for r in rr})==z['dates'];assert len({(r['date'],r['league'],r['game']) for r in rr})==z['games'];assert sum(r['y'] for r in rr)==z['hits']
   if not rr:continue
   n=len(rr);assert abs(sum(r['p'] for r in rr)/n-z['mean_p'])<1e-12;assert abs(sum(r['a'] for r in rr)/n-z['mean_ask'])<1e-12
   b=sum((r['p']-r['y'])**2-(r['a']-r['y'])**2 for r in rr)/n
   ll=sum(-math.log((r['p'] if r['y'] else 1-r['p'])/(r['a'] if r['y'] else 1-r['a'])) for r in rr)/n
   assert abs(b-z['brier_minus_ask'])<1e-12 and abs(ll-z['ll_minus_ask'])<1e-12
print('Verified input hashes, eligibility, grouping, target attainment, source matching, selected probabilities, exact-side grades, union and per-sport counts and scores.')
print('Graded union:',len(union),'intersection:',len(common),'games:',res['unique']['games'],'dates:',res['unique']['dates'])
print('Sport and market occurrence counts:',{mode:dict(Counter((r['league'],r['market'].split(':')[0]) for r in rr)) for mode,rr in raw.items()})
print('Tickets:',dict(tc),'fully binary graded:',dict(fully),'wins:',dict(wins),'grades:',dict(missing))
