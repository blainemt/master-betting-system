"""Paired 100k-draw Nov 4 replay with the exact saved roster and contracts."""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
import hashlib
import json
import resource
import numpy as np
import pandas as pd
from . import Engine,Game,Leg
from .scorelaw import attach
from .bridge_evaluate import digest,PANEL
from .backtest import metrics,paired


def run(completion,out):
    completion,out=Path(completion),Path(out);out.mkdir(parents=True,exist_ok=False)
    games=json.loads((completion/'nov4_games.json').read_text())['games']
    replay=json.loads((completion/'nov4_replay.json').read_text())
    bygame=defaultdict(list)
    for r in replay:
        if r['sport'] in ('nba','ncaab') and r.get('canonical_leg'):
            bygame[r['sport'],r['gid']].append(r)
    records=[];joints=[];exceptions=[];manifest={}
    laws={}
    for sport,label in [('nba','nba'),('ncaab','cbb')]:
        p=PANEL/f'{label}_walkforward_games.parquet';sha=digest(p);manifest[str(p)]=sha
        for r in pd.read_parquet(p,filters=[('date','==','2026-11-04')]).to_dict('records'):
            laws[sport,str(r['gid'])]=(r,p,sha)
    for name in ('nov4_games.json','nov4_replay.json'):
        manifest[str(completion/name)]=digest(completion/name)
    for data in games:
        game=Game.from_dict(data);rs=bygame[game.sport,game.game_id]
        if not rs:continue
        entry=laws.get((game.sport,game.game_id))
        if entry is None:
            exceptions.append(dict(sport=game.sport,gid=game.game_id,status='missing_score_law'));continue
        row,path,sha=entry
        try:challenger=attach(game,row,source=str(path),source_sha256=sha)
        except ValueError as exc:exceptions.append(dict(sport=game.sport,gid=game.game_id,status='rejected_law',reason=str(exc)));continue
        # Explicit 100k research simulation, cache one table only. Price all
        # queries before releasing this game; never retain a slate's samples.
        e=Engine([game],simulations=100000,cache_size=0)
        original=e.simulate(game.game_id)
        c=Engine([challenger],simulations=100000,cache_size=0)
        bridge=c.simulate(game.game_id)
        for r in rs:
            leg=Leg(**r['canonical_leg'])
            a=original.price([leg]);b=bridge.price([leg]);m=a['marginals'][0];n=b['marginals'][0]
            records.append(dict(r,p=n['p'],original=m['p'],baseline=r.get('baseline'),
                p_void=n['p_void'],original_p_void=m['p_void'],simulations=100000,
                bridge_mc_interval=n['mc_interval'],certified=False))
        tickets=defaultdict(list)
        for r in rs:tickets[r['ticket']].append(r)
        for ticket,rr in tickets.items():
            legs=[Leg(**r['canonical_leg']) for r in rr]
            a,b=original.price(legs),bridge.price(legs)
            joints.append(dict(ticket=ticket,sport=game.sport,gid=game.game_id,legs=len(legs),
                original_joint=a['joint_p'],bridge_joint=b['joint_p'],
                original_product=a['independence_p'],bridge_product=b['independence_p'],
                all_hit=int(all(r['y']==1 for r in rr)) if all(r['y'] is not None for r in rr) else None,
                original_mc_interval=a['joint_mc_interval'],bridge_mc_interval=b['joint_mc_interval'],
                simulations=100000,certified=False))
        del original,bridge,e,c
        print(game.sport,game.game_id,'100k replay',len(rs),'legs; peak_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
    # Side is part of identity: YES and NO of a ticker are different contracts.
    unique={}
    for r in records:
        key=(r['ticker'],json.dumps(r['canonical_leg'],sort_keys=True))
        unique.setdefault(key,r)
    groups=defaultdict(list)
    for r in unique.values():
        groups[r['sport']+':'+('prop' if r['canonical_leg']['market']=='prop' else 'game_line')].append(r)
        groups['all'].append(r)
    result={}
    for key,rs in groups.items():
        vs_original=[dict(r,baseline=r['original']) for r in rs]
        result[key]=dict(bridge=metrics(rs),original=metrics(rs,'original'),frozen=metrics(rs,'baseline'),
            bridge_minus_original=paired(vs_original),bridge_minus_frozen=paired(rs))
    stats=dict(marker='engine_round_2',comparisons=result,replay_rows=len(records),unique_contracts=len(unique),
        statuses=dict(Counter(r['status'] for r in records)),exceptions=exceptions,
        decision='RESEARCH_ONLY',promoted=[],certified_buckets=[],
        limitations=['single-day retrospective replay is not certification','missing boxes remain pending',
                    'playing probabilities are heuristic, not measured availability','no CLV, return or executable odds measured'])
    for name,obj in [('results.json',stats),('replay.json',records),('joints.json',joints),('input_manifest.json',manifest)]:
        (out/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--completion',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();run(a.completion,a.out)
