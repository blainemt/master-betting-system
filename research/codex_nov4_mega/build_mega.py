"""Build maximal feasible nested review alternatives, retaining the p floors.

No network or placement. SAFE50 document schema is preserved exactly.
The requested sizes are never silently substituted or reported as achieved.
"""
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone,timedelta
from itertools import combinations
import json,math,sys
import numpy as np
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');sys.path.insert(0,str(ROOT))
from research.codex_nov4_safe.build_safe import dependence,exposures_ok,option,dt
BASE=ROOT/'research/codex_nov4_mega';DEST=ROOT/'research/live_snipe/nov4'

def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'big_builder', now)

def read(p):return json.loads(Path(p).read_text())
def save(p,d):Path(p).write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')

def main():
    now=datetime.now(timezone.utc)
    rows=read(BASE/'candidates.json')+read(BASE/'college_candidates.json')
    from models.gamelines_certified import gate_leg
    rows=[r for r in rows if gate_leg(r)['eligible']]
    rows=[r for r in rows if r['p']>=(.92 if r['sport']=='cbb' else .85)
          and 0<r['price']<=r['p'] and dt(r['start_utc'])>=now+timedelta(minutes=20)]
    rows, registry_rejected = registry_review(rows, datetime.now(timezone.utc))
    if not rows:
        blocked = dict(status='BLOCKED_NO_CERTIFIED_LEGS', builder='BIG', legs=[], registry_rejected=registry_rejected, executable_multiplier=None, certified_joint_probability=None)
        print(json.dumps(blocked, indent=2))
        return blocked
    inputs=read(BASE/'model_inputs.json');art=inputs['research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json']
    forecasts=read(BASE/'game_model_forecasts.json')
    schedule={(g['sport'],g['event_id']):g for g in read(BASE/'schedules.json')}
    nba=[r for r in rows if r['sport'] in ('nba','nhl')]
    vectors,detail=dependence(nba,schedule,art,forecasts)
    selected=[];capacities=[];all_options={}
    for game in sorted({r['game'] for r in rows}):
        rr=[r for r in rows if r['game']==game];opts=[]
        for k in range(1,min(3,len(rr))+1):
            for legs in combinations(rr,k):
                if rr[0]['sport']=='cbb':
                    if k>1:continue
                    r=legs[0];o=dict(legs=list(legs),log_posted=-math.log(r['price']),joint_scenario=r['p'],
                         independent_p=r['p'],within_game_frechet_lower=r['p'],within_game_frechet_upper=r['p'],pair_correlations=[])
                else:
                    if not exposures_ok(legs):continue
                    o=option(list(legs),vectors[game])
                    if any(abs(p['rho'])>.35 for p in o['pair_correlations']):continue
                o['game']=game;opts.append(o)
        assert opts,game
        all_options[game]=opts
        # First maximize leg count without relaxing floors or stacking the same
        # outcome. Then prefer >=90% legs, then posted payout at that count.
        best=max(opts,key=lambda o:(len(o['legs']),sum(r['p']>=.90 for r in o['legs']),o['log_posted']))
        selected.append(best)
        capacities.append(dict(game=game,candidates=len(rr),max_legs=max(len(o['legs']) for o in opts),
             max_90_legs=max(sum(r['p']>=.90 for r in o['legs']) for o in opts),
             max_posted=max(math.exp(o['log_posted']) for o in opts)))
    b=sorted([dict(r) for o in selected for r in o['legs']],key=lambda r:(r['start_utc'],r['game'],r['ticker']))
    a=[r for r in b if r['p']>=.90]
    assert a and len(b)>len(a)
    stats={}
    for tag,L,target,mult in [('MEGA_A',a,[60,70],100),('MEGA_B',b,[80,100],300)]:
        doc=dict(prod_ask=math.prod(r['price'] for r in L),legs=L)
        assert max(Counter(r['game'] for r in L).values())<=3
        assert len({r['ticker'] for r in L})==len(L)
        # Atomic publication so external readers never see a partial document.
        temp=DEST/f'.chosen_{tag}.json.tmp';save(temp,doc);temp.replace(DEST/f'chosen_{tag}.json')
        groups=[]
        for game in sorted({r['game'] for r in L}):
            ll=[r for r in L if r['game']==game]
            if ll[0]['sport']=='cbb':
                r=ll[0];o=dict(joint_scenario=r['p'],within_game_frechet_lower=r['p'],within_game_frechet_upper=r['p'],pair_correlations=[])
            else:o=option(ll,vectors[game])
            groups.append({k:v for k,v in o.items() if k!='legs'}|dict(game=game,tickers=[r['ticker'] for r in ll]))
        posted=1/doc['prod_ask']
        stats[tag]=dict(requested_legs=target,requested_count_met=target[0]<=len(L)<=target[1],legs=len(L),
           games=len(groups),posted_multiplier=posted,target_posted_multiplier=mult,target_posted_met=posted>=mult,
           suggested_MIN_MULT=None,executable_multiplier=None,certified_joint_probability=None,probability_assumption='Marginal independence/copula scenarios only; no executable combo price',independent_model_hit=math.prod(r['p'] for r in L),
           residual_copula_scenario_hit=math.prod(o['joint_scenario'] for o in groups),
           within_game_lower_assuming_independent_games=math.prod(o['within_game_frechet_lower'] for o in groups),
           within_game_upper_assuming_independent_games=math.prod(o['within_game_frechet_upper'] for o in groups),
           global_dependence_free_lower=max(0.,sum(r['p'] for r in L)-len(L)+1),min_p=min(r['p'] for r in L),
           above90=sum(r['p']>=.9 for r in L),max_per_game=max(Counter(r['game'] for r in L).values()),
           kinds=dict(Counter(r['kind'] for r in L)),sports=dict(Counter(r['sport'] for r in L)),
           stake_dollars=1.50,posted_gross_payout_before_fees=1.50*posted,groups=groups)
    save(BASE/'selection.json',dict(generated_at=now.isoformat(),requested_build_feasible=False,
       status='LEG_COUNT_AND_PAYOUT_SHORTFALL; review alternatives only',tickets=stats,game_capacities=capacities,
       largest_nonredundant_count=sum(r['max_legs'] for r in capacities),
       maximum_posted_under_rules=math.prod(r['max_posted'] for r in capacities),
       max_count_at_90=sum(r['max_90_legs'] for r in capacities),pool_size=len(rows),
       shared_legs=len(a),B_extends_A=True,copula_details=detail,
       rules='p>=.90 A; p>=.85 B; CBB>=.92; ask<=p; >=20min; <=3/game; CBB<=1/game; no nested exposures; abs(binary rho)<=.35'))
    print(json.dumps({tag:{k:v for k,v in s.items() if k!='groups'} for tag,s in stats.items()},indent=2),flush=True)

if __name__=='__main__':main()
