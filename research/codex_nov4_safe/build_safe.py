"""Build review JSONs behind the shared selected-policy probability gate.

No API access. No placement capability. Enforces p>=.85, current ask<=p,
45-minute pregame gate, nonredundant exposures and <=3 legs per game.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib
import json
import math
import re
import sys

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.stats import rankdata
from models.sport_priors.team_scores import score_samples
from research.codex_nov4_kalshi.score import calibrate, key, canon

BASE = ROOT/'research/codex_nov4_safe'
DEST = ROOT/'research/live_snipe/nov4'
PT = ZoneInfo('America/Los_Angeles')


def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'safe_builder', now)

def read(path): return json.loads(Path(path).read_text())
def save(path, value): Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
def dt(value): return datetime.fromisoformat(value.replace('Z', '+00:00'))

def exposures_ok(legs):
    types = {r['kind'] for r in legs}
    semantic = {r['kind']+(':'+r['team'] if r['kind']=='TEAM_TOTAL' else '') for r in legs}
    return (len(semantic)==len(legs) and not types>={'TOTAL','TEAM_TOTAL'}
            and not types>={'ML','SPREAD'} and len(legs)<=3)

def dependence(rows, schedule, artifacts, forecasts):
    """Empirical residual copula, recalibrated to each exact marginal p.

    Jitter only breaks integer-score ties; it does not change marginal models.
    This is a dependence scenario, not a separately validated joint model.
    """
    result = {}; detail = {}
    for game in sorted({r['game'] for r in rows}):
        rr = [r for r in rows if r['game']==game]
        first = rr[0]; sport=first['sport']; eid=first['event_id']
        forecast=forecasts[sport+':'+eid]
        sim=score_samples([forecast['home_mean'],forecast['away_mean']],artifacts[sport])
        seed=int(hashlib.sha256((sport+eid).encode()).hexdigest()[:8],16)
        rng=np.random.default_rng(seed)
        # All markets see the same home/away futures, retaining dependence.
        continuous=np.repeat(sim,16,axis=0)+rng.uniform(-.4999,.4999,(len(sim)*16,2))
        g=schedule[sport,eid]; home=g['home']; vectors={}
        for r in rr:
            kind=r['kind']
            if kind=='TEAM_TOTAL': value=continuous[:,int(r['team']!=home)]
            elif kind=='TOTAL': value=continuous.sum(1)
            else:
                value=continuous[:,0]-continuous[:,1]
                if r['team']!=home: value=-value
            u=rankdata(value,method='average')/(len(value)+1)
            vectors[r['ticker']]=u>1-r['p']
        result[game]=vectors
        detail[game]=dict(residual_pairs=len(sim),copula_rows=len(continuous),seed=seed)
    return result,detail

def option(legs, vectors):
    joint=float(np.logical_and.reduce([vectors[r['ticker']] for r in legs]).mean())
    correlations=[]
    for a,b in combinations(legs,2):
        x=vectors[a['ticker']];y=vectors[b['ticker']]
        rho=float(np.corrcoef(x,y)[0,1])
        correlations.append(dict(a=a['ticker'],b=b['ticker'],rho=rho))
    return dict(legs=legs,log_posted=-sum(math.log(r['price']) for r in legs),
                joint_scenario=joint,independent_p=math.prod(r['p'] for r in legs),
                within_game_frechet_lower=max(0.,sum(r['p'] for r in legs)-len(legs)+1),
                within_game_frechet_upper=min(r['p'] for r in legs),
                pair_correlations=correlations)

def audit_props(inputs, markets):
    cal=inputs['data/iteration/cal_blend_v1.json']
    mapping={'KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists',
             'KXNHLPTS':'player_points'}
    players={s:{key(p['display']):p for p in inputs[f'data/predictions/{s}_2026-11-04.json']['players'].values()}
             for s in ('nba','nhl')}
    rows=[]
    for m in markets:
        series=m['ticker'].split('-')[0]
        base=series.removesuffix('PROT');market=mapping.get(base)
        if not market: continue
        sport='nba' if series.startswith('KXNBA') else 'nhl'
        name=m['title'].split(':')[0].strip();p=players[sport].get(key(name))
        if not p or market not in p['markets']: continue
        mod=p['markets'][market];raw=max(0.,min(1.,1-sum(mod['pmf'][:math.floor(m['floor_strike'])+1])))
        calibrated=calibrate(raw,cal['platt'][f'over|{sport}'])
        ask=float(m.get('yes_ask_dollars') or 0)
        if calibrated>=.80:
            rows.append(dict(ticker=m['ticker'],player=name,team=canon(p['team']),leg=m['title'],
                 raw_p=raw,p=calibrated,ask=ask,price_pass=0<ask<=calibrated,
                 floor85_pass=calibrated>=.85,projected_minutes=p.get('projected_minutes_adjusted'),
                 sample_n=mod.get('sample_n'),blowout_spread=p.get('blowout_spread'),
                 protected=series.endswith('PROT')))
    return sorted(rows,key=lambda r:-r['p'])

def main():
    now=datetime.now(timezone.utc)
    rows=read(BASE/'candidates.json')
    from models.gamelines_certified import gate_leg
    rows=[r for r in rows if gate_leg(r)['eligible']]
    rows=[r for r in rows if r['p']>=.85 and 0<r['ask_now']<=r['p'] and r['p']-r['ask_now']<=.15+1e-12
          and dt(r['start_utc'])>=now+timedelta(minutes=45)]
    rows, registry_rejected = registry_review(rows, datetime.now(timezone.utc))
    if not rows:
        blocked = dict(status='BLOCKED_NO_CERTIFIED_LEGS', builder='SAFE', legs=[], registry_rejected=registry_rejected, executable_multiplier=None, certified_joint_probability=None)
        print(json.dumps(blocked, indent=2))
        return blocked
    inputs=read(BASE/'model_inputs.json')
    artifacts=inputs['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    forecasts=read(BASE/'game_model_forecasts.json')
    schedule={(g['sport'],g['event_id']):g for g in read(BASE/'schedules.json')}
    vectors,detail=dependence(rows,schedule,artifacts,forecasts)
    options=[]; bygame=defaultdict(list)
    for game in sorted({r['game'] for r in rows}):
        rr=[r for r in rows if r['game']==game]
        for k in (1,2,3):
            for legs in combinations(rr,k):
                if not exposures_ok(legs): continue
                o=option(list(legs),vectors[game]);o['game']=game
                # Strong positive dependence is avoidable: reject these pairs.
                if any(pair['rho']>.35 for pair in o['pair_correlations']): continue
                bygame[game].append(len(options)); options.append(o)
    games=sorted(bygame)
    matrix=np.zeros((len(games)+1,len(options)))
    for j,game in enumerate(games):matrix[j,bygame[game]]=1
    matrix[-1,:]=[o['log_posted'] for o in options]
    bounds=Bounds(np.zeros(len(options)),np.ones(len(options)))
    integrality=np.ones(len(options))
    # Highest mathematical posted product among permitted, nonredundant options.
    maximum=sum(max(options[i]['log_posted'] for i in bygame[g]) for g in games)
    solutions={};stats={}
    for tag,lo,hi in [('CORE100',100.,150.),('CORE250',250.,350.)]:
        feasible=maximum>=math.log(lo)-1e-12
        # A short pool is blocked; never relax a target or probability gate.
        if not feasible: continue  # Never lower a target or probability gate.
        effective_lo=lo
        objective=np.array([-math.log(o['joint_scenario'])-.001*len(o['legs']) for o in options])
        constraints=LinearConstraint(matrix,np.r_[np.ones(len(games)),math.log(effective_lo)],
                                     np.r_[np.ones(len(games)),math.log(hi)])
        sol=milp(objective,integrality=integrality,bounds=bounds,constraints=constraints,
                 options=dict(time_limit=40,mip_rel_gap=.00001))
        assert sol.x is not None,(tag,sol.message)
        selected=[o for o,x in zip(options,sol.x) if x>.5]
        legs=sorted([dict(r) for o in selected for r in o['legs']],key=lambda r:(r['start_utc'],r['game'],r['ticker']))
        doc=dict(prod_ask=math.prod(r['price'] for r in legs),legs=legs)
        solutions[tag]=doc
        save(DEST/f'chosen_{tag}.json',doc)
        stats[tag]=dict(executable_multiplier=None,certified_joint_probability=None,probability_assumption='Marginal independence/copula scenarios only',nominal_range=[lo,hi],nominal_range_met=feasible,legs=len(legs),games=len(selected),
            posted_multiplier=1/doc['prod_ask'],independent_model_hit=math.prod(r['p'] for r in legs),
            residual_copula_scenario_hit=math.prod(o['joint_scenario'] for o in selected),
            same_game_dependence_lower_assuming_independent_games=math.prod(o['within_game_frechet_lower'] for o in selected),
            same_game_dependence_upper_assuming_independent_games=math.prod(o['within_game_frechet_upper'] for o in selected),
            global_dependence_free_lower=max(0.,sum(r['p'] for r in legs)-len(legs)+1),
            min_p=min(r['p'] for r in legs),above88=sum(r['p']>=.88 for r in legs),
            min_edge=min(r['p']-r['price'] for r in legs),
            kinds=dict(Counter(r['kind'] for r in legs)),max_legs_per_game=max(Counter(r['game'] for r in legs).values()),
            solver_status=int(sol.status),solver_message=sol.message,
            game_groups=[{k:v for k,v in o.items() if k!='legs'}|dict(tickers=[r['ticker'] for r in o['legs']]) for o in selected])
    if len(solutions) != 2: return dict(status='BLOCKED_TARGET_NOT_REACHED', tickets=stats)
    overlap=len({r['ticker'] for r in solutions['CORE100']['legs']}&{r['ticker'] for r in solutions['CORE250']['legs']})
    assert overlap>0
    prop_source=BASE/'capture/final_markets.json'
    if not prop_source.exists(): prop_source=BASE/'capture/markets.json'
    prop_audit=audit_props(inputs,read(prop_source))
    save(BASE/'prop_audit.json',prop_audit)
    save(BASE/'safe_candidates.json',rows)
    save(BASE/'selection.json',dict(generated_at=now.isoformat(),tickets=stats,shared_exact_legs=overlap,
         maximum_posted_under_rules=math.exp(maximum),candidate_count=len(rows),game_options=len(options),
         selection_rule='p>=.85, p>=ask, 45min, max3/game, no same exposure twice, no ML+spread, no total+team total, positive pair rho<=.35',
         mixed_prop_request_feasible=any(r['kind']=='PROP' for r in rows),
         qualified_prop_count=sum(r['floor85_pass'] and r['price_pass'] for r in prop_audit),copula_details=detail))
    print(json.dumps(dict(tickets={tag:{k:v for k,v in s.items() if k!='game_groups'} for tag,s in stats.items()},
          overlap=overlap,maximum_posted=math.exp(maximum)),indent=2))

if __name__ == '__main__': main()
