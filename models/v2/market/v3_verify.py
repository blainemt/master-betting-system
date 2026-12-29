"""Run date/label perturbations independently of scoring and holdout selection."""
import sys,copy,json
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]
league=sys.argv[1];sys.dont_write_bytecode=True;sys.path.insert(0,str(ROOT/f'models/v2/{league}'))
import v3_features as vf
checks=[]
if league=='nba':
 from features import load_games
 games=load_games()[:65];a,_=vf.build3(copy.deepcopy(games));pert=copy.deepcopy(games);day=pert[-1]['date']
 for g in pert:
  if g['date']==day:
   for r in g['rows']:
    for key in ['minutes','points','rebounds','assists','threes','fga','fta','turnovers','orb']:r[key]+=100
    r['starter']=1-r['starter']
 b,_=vf.build3(pert);exclude=['target_'+s for s in ['minutes','points','rebounds','assists','threes']];cols=[c for c in a.select_dtypes(include='number') if c not in exclude]
 np.testing.assert_array_equal(a.loc[a.date==day,cols].values,b.loc[b.date==day,cols].values)
 checks.append({'name':'v3_same_date_outcome_mutation','passed':True,'result':f'All numeric predictors unchanged on {day} after changing current box minutes, starter, usage inputs and outcomes; participation held fixed.'})
 # Counterfactual removal of current appearances changes only designated inferred-absence features.
 state=vf.build3(copy.deepcopy([g for g in games if g['date']<day]))[1];r=games[-1]['rows'][0];f,_,_=state.make3(r['pid'],r['team'],r['opponent'],r['home'],games[-1]['date'],[])
 candidates=[pid for pid,h in state.players.items() if h and h[-1]['team']==r['team'] and pid!=r['pid']]
 g,_,_=state.make3(r['pid'],r['team'],r['opponent'],r['home'],games[-1]['date'],candidates)
 clean=[c for c in f if c not in vf.SENSITIVE];assert all(f[c]==g[c] for c in clean)
 checks.append({'name':'v3_clean_features_independent_of_current_participation','passed':True,'result':'Changed inferred missing-player set; every feature retained by clean candidates unchanged.'})
elif league=='nhl':
 import core
 games,stats,summary=core.load();state=vf.State();day=games[20]['gameDate']
 for d in games:
  if d['gameDate']<day:state.update(d,stats,summary)
 d=next(x for x in games if x['gameDate']==day);p=copy.deepcopy(d['playerByGameStats']['homeTeam']['forwards'][0]);args=(d['homeTeam']['abbrev'],d['awayTeam']['abbrev'],day,str(d['id'])[:4],True,vf.starter(d,'awayTeam'))
 f,asof=state.make(p,*args)
 for k in ['toi','sog','goals','assists']:p[k]='59:59' if k=='toi' else 99
 g,_=state.make(p,*args);assert f==g and asof<day
 checks.append({'name':'v3_same_game_outcome_mutation','passed':True,'result':'Changing current skater TOI/SOG/goals/assists leaves all features unchanged. Explicit opponent starter ID intentionally held fixed.'})
else:
 import core
 d,g=core.load();d=d[d.date<'2021-01-01'].copy();a=core.build(d,g);day=a.date.max();a=vf.enrich(a,d,g);mut=d.copy()
 for c in core.STATS:mut.loc[mut.date==day,c]=99.
 b=vf.enrich(core.build(mut,g),mut,g);a=a[a.date==day];b=b[b.date==day];cols=[c for c in core.features(a) if c in b]
 np.testing.assert_array_equal(a[cols].values,b[cols].values)
 checks.append({'name':'v3_same_date_outcome_mutation','passed':True,'result':f'On {day}, changed every current player count, snap share and usage stat. All original and v3 predictors unchanged.'})
path=ROOT/f'models/v2/{league}/artifacts/v3/mutation_checks.json';path.write_text(json.dumps(checks,indent=2));print(json.dumps(checks))
