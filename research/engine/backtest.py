"""Reproducible date-batched walk-forward evaluation and Nov 4 exact-leg replay.

Run: OPENBLAS_NUM_THREADS=1 python3 -m research.engine.backtest --out ...
All source files/DBs are read-only; all output stays below research/engine.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import replace, asdict
from itertools import groupby
from pathlib import Path
import gzip
import hashlib
import json
import math
import numpy as np
import pandas as pd

from . import Engine, Leg
from .api import wilson
from .sources import ROOT, STAT, PriorState, load_games, load_players, norm, with_projection, timestamp

HERE = Path(__file__).resolve().parent
TAILS = [.85,.90,.95,.97,.99]
FIXED = {'points':[9.5,14.5,19.5,24.5,29.5], 'rebounds':[3.5,5.5,7.5,9.5],
         'assists':[2.5,4.5,6.5,8.5], 'threes':[.5,1.5,2.5,3.5],
         'sog':[1.5,2.5,3.5]}


def save(path, obj):
    path=Path(path).resolve()
    if not path.is_relative_to(HERE):
        raise ValueError('output must stay under research/engine')
    path.parent.mkdir(parents=True, exist_ok=True)
    # Run artifacts are immutable; new runs need a new output directory.
    with (gzip.open(path,'xt') if path.suffix=='.gz' else path.open('x')) as f:
        json.dump(obj,f,indent=None if path.suffix=='.gz' else 2,allow_nan=False)
        f.write('\n')


def production_oof():
    rows=defaultdict(list); manifests={}; notes=[]
    for sport in ('nba','nhl','nfl'):
        selection=ROOT/f'models/v2/{sport}/results.json'
        manifests[str(selection.relative_to(ROOT))]=hashlib.sha256(selection.read_bytes()).hexdigest()
        selected=json.loads(selection.read_text())['markets']
        nfl_lines={}
        if sport=='nfl':
            for r in pd.read_pickle(ROOT/'models/v2/nfl/artifacts/p0/features.pkl.gz').itertuples(index=False):
                nfl_lines[str(r.game_id),str(r.player_id),r.market]=(float(r.line),float(r.fixed_line))
        for market,info in selected.items():
            if market not in STAT:
                continue
            chosen=info['chosen']; base=chosen.replace('_empirical','')
            p=ROOT/f'models/v2/{sport}/artifacts/p0/{market}_{base}_holdout.npz'
            if not p.exists():
                notes.append(f'{sport}/{market}: no ID-keyed OOF archive for {chosen}');continue
            manifests[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
            with np.load(p,allow_pickle=True) as archive:
                d={key:archive[key] for key in ('id','date','p','target')}
            label='production_oof_selected' if chosen==base else 'production_oof_predecessor'
            stat=STAT[market]
            for i,identifier in enumerate(d['id']):
                gid,pid=str(identifier).rsplit(':',1)
                lines=FIXED.get(stat)
                if sport=='nhl' and stat=='points':
                    lines=[.5,1.5]
                if sport=='nfl':
                    lines=nfl_lines.get((gid,pid,market))
                    if not lines:
                        continue
                    pairs=list(zip(lines,d['p'][i]))
                elif lines is not None:
                    pairs=list(zip(lines,d['p'][i][1:]))
                else:
                    notes.append(f'{sport}/{market}: fixed-line schema unavailable');break
                for line,pred in pairs:
                    if np.isfinite(line):
                        rows[sport,gid].append(dict(pid=pid,stat=stat,line=float(line),baseline=float(pred),
                            baseline_kind=label,chosen_family=chosen,actual=float(d['target'][i]),date=str(d['date'][i])))
    # College OOS output uses a documented monthly walk-forward model.
    p=ROOT/'data/cbb/oos_contracts.parquet'
    manifests[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    for r in pd.read_parquet(p).itertuples(index=False):
        if r.kind not in ('moneyline','spread','total'):
            continue
        side=('home' if r.selected_side=='home_or_over' else 'away') if r.kind!='total' else ('over' if r.selected_side=='home_or_over' else 'under')
        # Native CBB stores the HOME MARGIN THRESHOLD, not a handicap.
        line=float(r.line)*(-1 if r.kind=='spread' and side=='home' else 1)
        rows['ncaab',str(r.game_id)].append(dict(leg=asdict(Leg(r.kind,side,line)),baseline=float(r.p),
            baseline_kind='production_oof_selected',actual_binary=int(r.y),date=r.game_day))
    # Existing CFB game-line challenger is explicitly blended with posted prices.
    p=ROOT/'research/loop_runs/nflcfb_2026-10-30/C_GAME_PREDICTIONS.jsonl'
    if p.exists():
        manifests[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
        for line in p.open():
            r=json.loads(line)
            if r.get('train_max_date','9999')>=r['date']:
                continue
            market='spread' if r['market']=='margin' else 'total'
            leg=Leg(market,'home' if market=='spread' else 'over',-r['line'] if market=='spread' else r['line'])
            rows['cfb',str(r['event'])].append(dict(leg=asdict(leg),baseline=float(r['p']),
                baseline_kind='existing_cfb_blended_challenger',actual_binary=int(r['y_binary']),date=r['date']))
    return rows,manifests,notes


def truth(row,leg,actual=None):
    if leg.market=='prop':
        if actual is None:
            return None
        v=actual-leg.line
    else:
        h,a=row.get('home_score'),row.get('away_score')
        if h is None or a is None:
            return None
        if leg.market in ('moneyline','spread'):
            v=(h-a if leg.side=='home' else a-h)+leg.line
        elif leg.market=='total':
            v=h+a-leg.line
        else:
            v=(h if leg.team in ('home',row['home']) else a)-leg.line
    if leg.side=='under':
        v=-v
    if v==0 and not leg.binary and not leg.inclusive:
        return None
    return int(v>=0 if leg.inclusive else v>0)


def metrics(rows, key='p'):
    rs=[r for r in rows if r.get('y') is not None and r.get(key) is not None]
    if not rs:
        return dict(n=0,games=0,log_loss=None,brier=None,tails={})
    p=np.clip([r[key] for r in rs],1e-6,1-1e-6); y=np.array([r['y'] for r in rs])
    tails={}
    for j,q in enumerate(TAILS):
        hi=TAILS[j+1] if j+1<len(TAILS) else 1.000001
        selected=[r for r in rs if q<=r[key]<hi]
        # One deterministic observation per game avoids fictitious independent rung N.
        unique={}
        for r in selected:
            unique.setdefault((r['sport'],r['gid']),r)
        u=list(unique.values()); n=len(u); wins=sum(r['y'] for r in u)
        claim=float(np.mean([r[key] for r in u])) if n else None
        interval=wilson(wins,n) if n else [None,None]
        tails[str(q)]=dict(n_contracts=len(selected),games=n,mean_p=claim,hit_rate=wins/n if n else None,
            gap=(wins/n-claim) if n else None,wilson=interval,
            statistical_gate=bool(n>=200 and interval[0]>=claim-.02),certified=False)
    return dict(n=len(rs),games=len({(r['sport'],r['gid']) for r in rs}),
        log_loss=float(-(y*np.log(p)+(1-y)*np.log1p(-p)).mean()),brier=float(((p-y)**2).mean()),tails=tails)


def paired(rows):
    rs=[r for r in rows if r.get('baseline') is not None and r.get('y') is not None]
    if not rs:
        return dict(n=0,game_clusters=0,delta_log_loss=None,ci95=None)
    groups=defaultdict(list)
    for r in rs:
        p,b=np.clip([r['p'],r['baseline']],1e-6,1-1e-6);y=r['y']
        delta=-y*math.log(p)-(1-y)*math.log1p(-p)+y*math.log(b)+(1-y)*math.log1p(-b)
        groups[r['sport'],r['gid']].append(delta)
    values=np.array([np.mean(v) for v in groups.values()])
    rng=np.random.default_rng(4401)
    boot=values[rng.integers(0,len(values),(2000,len(values)))].mean(1)
    return dict(n=len(rs),game_clusters=len(values),delta_log_loss=float(values.mean()),
        ci95=[float(np.quantile(boot,.025)),float(np.quantile(boot,.975))],
        weighting='equal per game after averaging same-game contract losses')


def leg_from_ticket(r,game):
    market=r.get('market') or r.get('kind'); selection=r.get('selection','yes').lower()
    kind=r.get('kind','').upper(); line=float(r.get('line') or 0)
    if market in STAT:
        player=next((p for p in game.players if norm(p.name)==norm(r.get('player'))),None)
        if player is None:
            raise ValueError('player missing from timestamped roster')
        # Nov4 Kalshi N+ counts are represented by half-point strict lines.
        return Leg('prop','under' if selection in ('no','under') else 'over',line,
                   player_id=player.player_id,stat=STAT[market],team=player.team,binary=True,
                   inclusive=selection=='no' and float(line).is_integer())
    kind={'ML':'moneyline','SPREAD':'spread','TOTAL':'total','TEAM_TOTAL':'team_total'}.get(kind,market.lower())
    if kind in ('moneyline','spread'):
        side=r.get('side') or selection
        if side not in ('home','away'):
            side='home' if r.get('team') in (game.home,game.context.get('home_abbr')) else 'away' if r.get('team') in (game.away,game.context.get('away_abbr')) else None
        if side is None:
            raise ValueError('ambiguous selected team')
        if selection=='no':
            # NO on a strict spread threshold includes equality; cannot guess settlement.
            raise ValueError('NO spread/moneyline requires explicit canonical contract')
    else:
        side='under' if selection in ('under','no') else 'over'
    return Leg(kind,side,line,team=r.get('team') if kind=='team_total' else None,
               binary=True,inclusive=selection=='no' and float(line).is_integer())


def run(out, max_games=160, simulations=10000):
    out=Path(out).resolve()
    if out.exists():
        raise ValueError('new output directory required')
    out.mkdir(parents=True)
    histories,manifest=load_games(); print('game inventories', {s:len(v) for s,v in histories.items()},flush=True)
    production,bm,notes=production_oof();manifest.update(bm)
    # Exact archived issuance for Nov 4; do not read the mutable daily forecasts.
    p=ROOT/'research/codex_nov4_safe/model_inputs.json'
    archived=json.loads(p.read_text());manifest[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    forecasts={s:archived[f'data/predictions/{s}_2026-11-04.json'] for s in ('nba','nhl')}
    ticket_paths=sorted((ROOT/'data/real_bets').glob('*nov4*legs.json'))
    tickets={p.name:json.loads(p.read_text()).get('legs',[]) for p in ticket_paths}
    for legs in tickets.values():
        for leg in legs:
            if leg.get('sport')=='cbb':
                leg['sport']='ncaab'  # local copy only; frozen files remain read-only
    for p in ticket_paths:
        manifest[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
    ticket_gids={str(r.get('event_id')) for rs in tickets.values() for r in rs}
    engine=Engine(simulations=simulations,cache_size=1)
    records=[]; replay=[]; joint=[]; saved_games={}; diagnostics=[]; inventory={}; nov_games={}
    for sport in ('nba','nhl','ncaab','nfl','cfb'):
        import gc
        players,pm=load_players(sports=(sport,)); manifest.update(pm)
        labels=defaultdict(list)
        for player in players:
            labels[sport,str(player['gid'])].append(player)
        del players
        gc.collect()
        print(sport, 'loaded labels', sum(map(len,labels.values())), flush=True)
        # Bridge native NHL and ESPN IDs by exact day AND both teams.
        hockey_labels={}
        if sport=='nhl':
            for row in histories[sport]:
                if labels[sport,row['gid']]:
                    hockey_labels[row['date'],row['home'],row['away']]=labels[sport,row['gid']]
            for row in histories[sport]:
                if not labels[sport,row['gid']]:
                    labels[sport,row['gid']]=hockey_labels.get((row['date'],row['home'],row['away']),[])
        import resource
        print(sport,'peak_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
        history=histories[sport]
        aliases=defaultdict(set)
        for row in history:
            aliases[row['date'],row['home'],row['away']].add(row['gid'])
        # Deduplicate NHL native/ESPN representations before ratings and sampling.
        if sport=='nhl':
            unique={}
            for r in history:
                key=r['date'],r['home'],r['away']
                if key not in unique or r['gid'] in ticket_gids:
                    unique[key]=r
            history=sorted(unique.values(),key=lambda r:(r['date'],r['gid']))
        eligible=[r for r in history if '2025-10-01'<=r['date']<'2026-11-05' and r.get('home_score') is not None]
        indices=np.linspace(0,max(0,len(eligible)-1),min(max_games,len(eligible)),dtype=int)
        chosen={eligible[i]['gid'] for i in indices}
        chosen.update(r['gid'] for r in eligible if r['date']=='2026-11-04')
        state=PriorState(sport); evaluated=0
        for day,batch in groupby(history,key=lambda r:r['date']):
            batch=list(batch)
            for row in batch:
                if row['gid'] not in chosen:
                    continue
                game=state.build(row)
                game=replace(game,context=dict(game.context,event_aliases=sorted(aliases[day,game.home,game.away])))
                if day=='2026-11-04' and sport in forecasts:
                    try:
                        game=with_projection(game,forecasts[sport],as_of='2026-11-04T16:30:00+00:00')
                    except ValueError as exc:
                        notes.append(f'{sport}/{row["gid"]}: archived projection rejected: {exc}')
                engine.register(game);sim=engine.simulate(game.game_id);evaluated+=1
                if day=='2026-11-04':
                    saved_games[sport+':'+game.game_id]=game.to_dict();nov_games[sport,game.game_id]=(game,row)
                actuals={p['pid']:p for p in labels[sport,row['gid']]}
                def add(leg,baseline=None,baseline_kind=None,actual=None,design='synthetic_ladder',extra=None):
                    y=truth(row,leg,actual)
                    if y is None:
                        return
                    _,w,l,_,_=sim.masks(leg)
                    denom=int(w.sum()+l.sum())
                    if not denom:
                        return
                    # Historical boxes omit nonparticipants: these are conditional labels.
                    r=dict(sport=sport,gid=game.game_id,date=day,family=leg.stat if leg.market=='prop' else leg.market,
                        side=leg.side,line=leg.line,player_id=leg.player_id,p=float(w.sum()/denom),y=y,
                        baseline=baseline,baseline_kind=baseline_kind,design=design,features_asof=game.features_asof)
                    if extra:
                        r.update(extra)
                    records.append(r)
                # Ex-ante diagnostic ladders; explicitly not actual offered evidence.
                add(Leg('moneyline','home'))
                for z in (-2.58,-1.88,-1.64,-1.28,-1.04,0,1.04,1.28,1.64,1.88,2.58):
                    sd=math.sqrt(2)*game.score_sd
                    add(Leg('spread','home',math.floor(-(game.home_mean-game.away_mean)+z*sd)+.5))
                    add(Leg('total','over',max(.5,math.floor(game.home_mean+game.away_mean+z*sd)+.5)))
                    for team,mean in ((game.home,game.home_mean),(game.away,game.away_mean)):
                        add(Leg('team_total','over',max(.5,math.floor(mean+z*game.score_sd)+.5),team=team))
                for contract in production.get((sport,row['gid']),[]):
                    if 'leg' in contract:
                        leg=Leg(**contract['leg'])
                        if truth(row,leg)!=contract['actual_binary']:
                            notes.append(f'{sport}/{row["gid"]}: production truth mismatch, skipped');continue
                        add(leg,contract['baseline'],contract['baseline_kind'],design='archived_oof_contract')
                    else:
                        pid=contract['pid'];stat=contract['stat']
                        if pid not in sim.players or stat not in sim.players[pid]:
                            continue
                        leg=Leg('prop','over',contract['line'],player_id=pid,stat=stat)
                        actual=actuals.get(pid,{}).get('stats',{}).get(stat)
                        if actual is not None and actual!=contract['actual']:
                            notes.append(f'{sport}/{row["gid"]}/{pid}: official/OOF actual mismatch');continue
                        # Saved OOF target is an outcome label, never a feature.
                        actual=contract['actual']
                        add(leg,contract['baseline'],contract['baseline_kind'],actual,'fixed_oof_prop_rung')
                        add(replace(leg,side='under'),1-contract['baseline'],contract['baseline_kind'],actual,'fixed_oof_prop_rung')
                # College/football props not present in ID-keyed OOF artifacts still get diagnostics.
                for player in game.players:
                    label=actuals.get(player.player_id)
                    if not label:
                        continue
                    for stat,actual in label['stats'].items():
                        if stat not in sim.players.get(player.player_id,{}):
                            continue
                        mean=player.opportunity*player.rates.get(stat,0.)
                        for frac in (.2,.5,1.):
                            line=max(.5,math.floor(mean*frac)+.5)
                            add(Leg('prop','over',line,player_id=player.player_id,stat=stat),actual=actual)
                # Every Nov4 ticket is replayed with frozen legs; identical contracts
                # across tickets remain in replay but are deduplicated for metrics.
                if day=='2026-11-04':
                    for ticket,legs in tickets.items():
                        rr=[];canonical=[]
                        for r in legs:
                            if str(r.get('event_id'))!=game.game_id or r.get('sport')!=sport:
                                continue
                            try:
                                leg=leg_from_ticket(r,game);pr=sim.price([leg])['marginals'][0]
                                actual=actuals.get(leg.player_id,{}).get('stats',{}).get(leg.stat) if leg.market=='prop' else None
                                y=truth(row,leg,actual)
                                value=dict(ticket=ticket,ticker=r['ticker'],sport=sport,gid=game.game_id,date=day,
                                    family=leg.stat if leg.market=='prop' else leg.market,p=pr['p'],p_void=pr['p_void'],
                                    y=y,baseline=r.get('model_p',r.get('p')),baseline_kind='frozen_nov4_ticket',
                                    design='exact_ticket_replay',status='graded' if y is not None else 'pending_box',
                                    canonical_leg=asdict(leg),features_asof=game.features_asof)
                                canonical.append(leg);rr.append(value);replay.append(value)
                            except (ValueError,KeyError) as exc:
                                replay.append(dict(ticket=ticket,ticker=r.get('ticker'),sport=sport,gid=game.game_id,
                                    status='unsupported',reason=str(exc)))
                        if canonical:
                            p=sim.price(canonical)
                            joint.append(dict(ticket=ticket,sport=sport,gid=game.game_id,legs=len(canonical),
                                joint_p=p['joint_p'],independence_p=p['independence_p'],
                                joint_nonloss_p=p['joint_nonloss_p'],fully_graded=all(r.get('y') is not None for r in rr),
                                all_hit=int(all(r['y']==1 for r in rr)) if all(r.get('y') is not None for r in rr) else None))
                if evaluated<=3 or day=='2026-11-04':
                    diagnostics.append(dict(sport=sport,gid=game.game_id,players=len(game.players),
                        home_mean=float(sim.scores[:,0].mean()),away_mean=float(sim.scores[:,1].mean()),
                        home_sd=float(sim.scores[:,0].std()),away_sd=float(sim.scores[:,1].std()),
                        residual_share={t:float(sim.players[pid].get('points',np.zeros(sim.n)).mean()/max(sim.scores[:,k].mean(),.01))
                            for k,(t,pid) in enumerate(sim.latents['residual'].items())}))
                if evaluated%25==0:
                    print(sport,'simulated',evaluated,'/',len(chosen),flush=True)
            # Entire date must be forecast before that date's results enter state.
            for row in batch:
                state.update(row,labels[sport,row['gid']])
        inventory[sport]=dict(history_games=len(history),eligible_games=len(eligible),evaluated_games=evaluated)
        # Preserve completed sport work even if a later loader fails.
        save(out/(sport+'_checkpoint.json.gz'),dict(records=[r for r in records if r['sport']==sport],
            replay=[r for r in replay if r['sport']==sport],joint=[r for r in joint if r['sport']==sport],
            saved_games={k:v for k,v in saved_games.items() if k.startswith(sport+':')},
            inventory=inventory[sport],notes=notes,diagnostics=[r for r in diagnostics if r['sport']==sport]))
        print(sport,'complete',evaluated,'peak_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
        del state,labels,hockey_labels
        gc.collect()
    groups=defaultdict(list)
    for r in records:
        groups[r['sport']+':'+r['family']].append(r)
    comparisons={}
    for key,rs in groups.items():
        paired_rows=[r for r in rs if r['baseline'] is not None]
        comparisons[key]=dict(engine=metrics(rs),paired_engine=metrics(paired_rows),
            baseline=metrics(paired_rows,'baseline'),paired=paired(paired_rows),
            baseline_kinds=dict(Counter(r['baseline_kind'] for r in paired_rows)))
    dedup={r['ticker']:r for r in replay if r.get('p') is not None}
    replay_metrics=dict(engine=metrics(list(dedup.values())),production=metrics(list(dedup.values()),'baseline'),
        paired=paired(list(dedup.values())),unique_graded=sum(r.get('y') is not None for r in dedup.values()),
        statuses=dict(Counter(r['status'] for r in replay)))
    result=dict(marker='engine_round_1',simulations=simulations,inventory=inventory,comparisons=comparisons,
        nov4=replay_metrics,diagnostics=diagnostics,notes=sorted(set(notes)),
        methodology='strict earlier-date state; deterministic holdout sampling; fixed parameters; no holdout tuning',
        limitations=['synthetic ladders are diagnostics, not offered contracts or certification',
            'historical inferred rosters lack archived scratch probabilities; props graded conditional on observed participation',
            'some NBA production empirical distributions lack saved OOF arrays; predecessor marked explicitly',
            'no CLV is measured; no model promoted; no certified ticket admission'])
    save(out/'results.json',result);save(out/'predictions.json.gz',records)
    save(out/'nov4_replay.json',replay);save(out/'nov4_same_game_joints.json',joint)
    save(out/'nov4_games.json',dict(games=list(saved_games.values())))
    save(out/'input_manifest.json',manifest)
    save(out/'promotion.json',dict(version='joint-engine-r1',promoted=[],certified_buckets=[],
        decision='RESEARCH_ONLY',reasons=['requires current-production OOS wins, certified tails, point-in-time availability and positive CLV'],
        comparisons={k:v['paired'] for k,v in comparisons.items()}))
    print('saved',out,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=HERE/'artifacts/engine_round_1')
    ap.add_argument('--max-games',type=int,default=160);ap.add_argument('--simulations',type=int,default=10000)
    args=ap.parse_args()
    if args.max_games<=0:
        ap.error('--max-games must be positive')
    run(args.out,args.max_games,args.simulations)
