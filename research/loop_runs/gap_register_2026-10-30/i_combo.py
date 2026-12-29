"""Dependence audit from frozen graded list inputs. Reads only existing evidence."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import json,sys,itertools,hashlib
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import pandas as pd
from parlay_lab.walkforward_dependence import walkforward_pairs,descriptive,score
OUT=Path(__file__).parent;SOURCE=ROOT/'research/loop_runs/combo_rules_2026-10-30'

def dabble_audit():
    from odds_hist.eval import norm
    from math import prod
    source=ROOT/'data/real_entries.jsonl';entries=[json.loads(s) for s in source.read_text().splitlines()]
    out=[]
    for entry in entries:
        if entry.get('venue')!='Dabble US':continue
        grades=[]
        for leg in entry.get('legs',[]):
            gid=str(leg.get('event_id'));path=ROOT/'data/raw/nba_box'/f'{gid}.json'
            actual=None;team_id=None;started=None
            if path.exists():
                box=json.loads(path.read_text());started=box.get('date');matches=[]
                for team in box.get('players',[]):
                    for stat in team.get('statistics',[])[:1]:
                        for a in stat.get('athletes',[]):
                            if norm(a.get('athlete',{}).get('displayName',''))!=norm(leg.get('player','')) or a.get('didNotPlay'):continue
                            v=dict(zip(stat.get('keys',[]),a.get('stats',[])))
                            key=leg['market'].replace('PROP:player_','')
                            key={'threes':'threePointFieldGoalsMade-threePointFieldGoalsAttempted'}.get(key,key)
                            if key in v:
                                try:matches.append((float(v[key].split('-')[0] if key.startswith('threePoint') else v[key]),str(team['team']['id'])))
                                except (ValueError,TypeError):pass
                if len(matches)==1:actual,team_id=matches[0]
            line=float(leg['line']);hit=None if actual is None or actual==line else int(actual>line if leg['selection']=='over' else actual<line)
            pregame=bool(started and datetime.fromisoformat(entry['placed_at'])<datetime.fromisoformat(started.replace('Z','+00:00')))
            grades.append(dict(event_id=gid,player=leg.get('player'),market=leg['market'],line=line,selection=leg['selection'],actual=actual,hit=hit,team_id=team_id,model_prob=leg.get('model_prob'),moved_line=leg.get('moved_line'),pregame=pregame))
        complete=all(g['hit'] is not None for g in grades)
        out.append(dict(entry_id=entry['id'],placed_at=entry['placed_at'],n=len(grades),games=len({g['event_id'] for g in grades}),hits=sum(g['hit'] or 0 for g in grades),complete=complete,all_hit=int(all(g['hit']==1 for g in grades)) if complete else None,independent_joint=prod(g['model_prob'] for g in grades) if all(g['model_prob'] is not None for g in grades) else None,moved_line_count=sum(bool(g['moved_line']) for g in grades),pregame=all(g['pregame'] for g in grades),legs=grades,certified_current_incumbent=False,note='Only three overlapping dated slips; moved-line probabilities not assumed to match strike. No fit or promotion.'))
    return {'source':str(source.relative_to(ROOT)),'sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'entries':out,'promotion':False}


def main():
    # Exact saved timestamps; Oct30 current-blend replay is counterfactual, not certified.
    path=SOURCE/'time_safe_current_blend_legs.jsonl';raw=[json.loads(s) for s in path.read_text().splitlines()]
    # Preserve earliest contract once; pick one softest rung per player/stat/side.
    by={};skips=Counter()
    for r in raw:
        if r.get('y') not in (0,1) or not 0<float(r.get('p',0))<1:skips['nonbinary_or_probability']+=1;continue
        if datetime.fromisoformat(r['captured_at'])>=datetime.fromisoformat(r['start_utc']):skips['not_pregame']+=1;continue
        key=(r['league'],r['event_id'],r['player'],r['stat'],r['side'])
        if key not in by or (r['p'],r['contract_id'])>(by[key]['p'],by[key]['contract_id']):by[key]=r
    games=defaultdict(list)
    for r in by.values():games[(r['league'],r['event_id'])].append(r)
    pairs=[]
    for (sport,gid),rows in games.items():
        for a,b in itertools.combinations(sorted(rows,key=lambda r:r['contract_id']),2):
            if a['player'] and a['player']==b['player']:continue
            # Stat/side-specific families; no pooling More and Less dependence.
            family=sport+':'+ '+'.join(sorted([a['stat']+':'+a['side'],b['stat']+':'+b['side']]))
            pairs.append(dict(family=family,game_id=sport+':'+gid,date=a['date'],p1=a['p'],p2=b['p'],y1=a['y'],y2=b['y'],ids=[a['contract_id'],b['contract_id']]))
    frame=pd.DataFrame(pairs);d,fits=walkforward_pairs(frame)
    result={'source':str(path.relative_to(ROOT)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'raw_legs':len(raw),'deduplicated_rungs':len(by),'pairs':len(d),'games':int(d.game_id.nunique()),'exclusions':dict(skips),'promotion':False,'reason':'counterfactual current blend, sparse earlier games by stat/side, no independently issued joint forecast archive','recommended_game_cap':1,'fits':fits,'families':{}}
    for family,x in d.groupby('family',sort=True):
        result['families'][family]={'descriptive':descriptive(x),'walkforward':score(x)}
    teammate=[json.loads(line) for line in (SOURCE/'saved_pairs.jsonl').read_text().splitlines()]
    if teammate:
        td=pd.DataFrame(teammate).rename(columns={'game':'game_id'})
        tf,ts=walkforward_pairs(td)
        result['saved_teammate_points_assists']={'descriptive':descriptive(td),'walkforward':score(tf),'fits':ts,'note':'saved marginal Model versions vary; seven games, insufficient earlier games'}
    result['dabble_ticket_audit']=dabble_audit()
    # Prior finished pair/actual ticket evidence, retained rather than recomputed.
    for name in ['correlated_stacks.json','oct29_style_replays.json','daily_plan_exact_replay.json']:
        p=SOURCE/name
        if p.exists():result['prior_'+name.replace('.json','')]=json.loads(p.read_text())
    d.to_json(OUT/'I_COMBO_PAIRS.jsonl',orient='records',lines=True)
    (OUT/'I_COMBO_RESULTS.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Combo diagnostic',len(d),'pairs',d.game_id.nunique(),'games','eligible earlier fits',len(fits),'NO PROMOTION',flush=True)
if __name__=='__main__':main()
