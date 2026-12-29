"""Offline 4–10-leg paper tickets; one leg per game. Never contacts an exchange."""
import argparse
import json
import math
from pathlib import Path
import time

from common import HERE, fee, load, save, stamp
from detect import validate


def ticket(legs,retention=.8,contracts=100,coefficient=.07):
    if not 4<=len(legs)<=10:raise ValueError('Require 4–10 legs')
    if len({r['game_key'] for r in legs})!=len(legs):raise ValueError('Only one leg per game')
    if any(not r.get('qualified') or r.get('side')!='yes' for r in legs):raise ValueError('Require qualified YES legs')
    if not 0<retention<=1 or contracts<1:raise ValueError('Invalid quote scenario')
    product=math.prod(r['price'] for r in legs)
    joint=math.prod(r['p'] for r in legs)
    # Maker payout retention is a scenario, not a quote or an execution promise.
    parent_price=product/retention
    if parent_price>=1:raise ValueError('Invalid parent price')
    parent_fee=fee(parent_price,contracts,coefficient)
    cost=parent_price+parent_fee
    stressed=math.prod(max(0.,r['p']-.08) for r in legs)
    return dict(marker='coinflip_round_1',generated_at=stamp(),paper_only=True,order_ready=False,
        status='paper_scenario_requires_actual_combo_quote',prod_ask=product,joint_model=joint,
        joint_probability_basis='Product assumes independence across games; shared model error remains.',
        frechet_lower=max(0.,sum(r['p'] for r in legs)-len(legs)+1),
        common_probability_error_8pp_joint=stressed,
        posted_multiplier=1/product,maker_payout_retention_scenario=retention,
        maker_multiplier_before_fees=1/parent_price,multiplier_after_fees=1/cost,
        expected_return_per_dollar=joint/cost-1,stressed_expected_return_per_dollar=stressed/cost-1,
        parent_price_scenario=parent_price,fee_per_contract_scenario=parent_fee,
        fee_coefficient=coefficient,scenario_contracts=contracts,scenario_stake=cost*contracts,
        execution_quote=None,legs=legs)


def build(rows,min_multiplier=250,retention=.8,contracts=100,max_tickets=7):
    best={}
    for r in rows:
        if not r.get('qualified') or r.get('p',0)<.85 or r.get('side')!='yes':continue
        game=r.get('game_key')
        if not game:continue
        rank=lambda x:(x['p']/x['price'],x['p'],x['ticker'])
        if game not in best or rank(r)>rank(best[game]):best[game]=r
    candidates=sorted(best.values(),key=lambda r:(-r['p']/r['price'],r['ticker']))[:40]
    # Bounded beam over distinct games, with no repeated-game paths.
    beams={0:[[]]}
    for r in candidates:
        for n in range(min(10,len(beams)),0,-1):
            paths=beams.get(n,[])+[old+[r] for old in beams.get(n-1,[])]
            paths.sort(key=lambda rr:sum(math.log(x['p']/x['price']) for x in rr),reverse=True)
            beams[n]=paths[:250]
    tickets=[]
    for n in range(4,11):
        options=[]
        for path in beams.get(n,[]):
            t=ticket(path,retention,contracts)
            if t['multiplier_after_fees']>=min_multiplier and t['expected_return_per_dollar']>0:options.append(t)
        if options:tickets.append(max(options,key=lambda t:t['expected_return_per_dollar']))
    return tickets[:max_tickets]


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--flags',required=True,type=Path)
    p.add_argument('--policy',type=Path,default=HERE/'policy.json')
    p.add_argument('--output-dir',required=True,type=Path)
    p.add_argument('--min-multiplier',type=float,default=250)
    p.add_argument('--retention',type=float,default=.8)
    p.add_argument('--contracts',type=int,default=100)
    args=p.parse_args(argv)
    if args.min_multiplier<250:p.error('BLAINE.md requires at least a 250x ticket scenario')
    if not 0<args.retention<=1 or args.contracts<1:p.error('invalid retention or contract quantity')
    d=load(args.flags);policy=load(args.policy);rows=d.get('candidates',[])
    now=time.time()
    for r in rows:validate(r,policy,now)
    ts=build(rows,args.min_multiplier,args.retention,args.contracts)
    args.output_dir.mkdir(parents=True,exist_ok=False)
    for t in ts:save(args.output_dir/f'chosen_coinflip_{len(t["legs"])}.json',t)
    summary=dict(marker='coinflip_round_1',generated_at=stamp(),paper_only=True,order_ready=False,
        input_flags=str(args.flags),candidates=len(rows),qualified=sum(r['qualified'] for r in rows),
        tickets=len(ts),min_multiplier=args.min_multiplier,
        reason='Built paper scenarios' if ts else 'Insufficient independently qualified fresh legs; no padding.',
        placed_or_requested=0)
    save(args.output_dir/'build_summary.json',summary);print(json.dumps(summary,indent=2))
    return 0


if __name__=='__main__':raise SystemExit(main())
