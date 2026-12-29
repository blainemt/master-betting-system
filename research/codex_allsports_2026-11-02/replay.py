"""Evaluate the frozen new policy on the exact graded prop lines we can join.
This is a retrospective forecast replay, not a claim it was issued at the time.
"""
import gzip,json,sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.harness import norm_name
from models.sport_priors.core import masses
from models.sport_priors.validation import metrics,paired_loss,cluster_interval
from graded import price
OUT=Path(__file__).resolve().parent
PT=ZoneInfo('America/Los_Angeles')

def run():
    indices,artifacts={},{}
    for sport in ('nhl','nfl','cfb'):
        artifacts[sport]=json.loads((OUT/f'{sport}_artifacts.json').read_text())
        indices[sport]={}
        with gzip.open(OUT/f'{sport}_features.jsonl.gz','rt') as f:
            for r in map(json.loads,f):
                if r['season']>=2025:
                    indices[sport][(norm_name(r['name']),r['date'],r['market'])]=r
    rows=[];miss=defaultdict(int)
    with gzip.open(OUT/'graded_rows.jsonl.gz','rt') as f:
        for r in map(json.loads,f):
            sport,market=r['sport'],r['market']
            if market not in artifacts[sport] or r['side'] not in ('over','under','yes','no','More','Less','more','less') or r.get('line') is None:
                miss['unsupported_market_or_side']+=1;continue
            day=datetime.fromisoformat(r['start'].replace('Z','+00:00')).astimezone(PT).date().isoformat()
            features=indices[sport].get((norm_name(r.get('player') or ''),day,market))
            if not features:
                miss['no_exact_named_player_date_match']+=1;continue
            art=artifacts[sport][market]
            if art['calibration_cutoff']>=day:
                raise ValueError('replay cutoff leakage')
            line=r['line'];actual=features['y'];over=r['side'].lower() in ('over','yes','more')
            if actual==line:
                miss['push_or_grade_disagreement']+=1;continue
            y=int(actual>line) if over else int(actual<line)
            if y!=r['y']:
                miss['push_or_grade_disagreement']+=1;continue
            po,pu,pp=masses(features['mean'],line,art)
            p=float(po if over else pu);push=float(pp)
            # Dabble/book evaluations are conditional on a nonpush; Kalshi
            # N+ quotes should be half-integer boundaries and have no push.
            conditional=p/max(1-push,1e-12)
            new=dict(r,issued_model_p=r['p'],prequential_p=r['after'],after=conditional,push=push,
                     features_asof=features['features_asof'],n_current=features['n_current'],n_last=features['n_last'],gid=features['gid'])
            new['price_evaluation']=price(new)
            rows.append(new)
    grouped=defaultdict(list)
    for r in rows:grouped[(r['sport'],r['market'],r['side'])].append(r)
    summaries=[]
    for key,rs in sorted(grouped.items()):
        old,new,y=[np.array([r[k] for r in rs]) for k in ('issued_model_p','after','y')]
        ids=[r['gid'] for r in rs]
        summaries.append(dict(sport=key[0],market=key[1],side=key[2],before=metrics(old,y,ids),after=metrics(new,y,ids),paired=paired_loss(old,new,y,ids)))
    priced=defaultdict(list)
    for r in rows:
        pe=r['price_evaluation']
        if pe:priced[(r['sport'],r['market'],r['side'],pe['kind'])].append(r)
    prices=[]
    for key,rs in sorted(priced.items()):
        pnls=[r['price_evaluation']['pnl'] for r in rs]
        has_pnl=all(x is not None for x in pnls)
        positive=[r for r in rs if r['price_evaluation']['predicted']>0]
        edge_pnl=[r['price_evaluation']['pnl'] for r in positive] if has_pnl else []
        prices.append(dict(sport=key[0],market=key[1],side=key[2],venue_assumption=key[3],n=len(rs),games=len({r['gid'] for r in rs}),
            hit=float(np.mean([r['y'] for r in rs])),predicted=float(np.mean([r['after'] for r in rs])),
            break_even=float(np.mean([r['price_evaluation']['be'] for r in rs])),
            mean_pnl=float(np.mean(pnls)) if has_pnl else None,
            game_cluster_95=cluster_interval(pnls,[r['gid'] for r in rs]) if has_pnl else None,
            # Evaluate only a rule stated before examining outcomes: p>cost.
            positive_edge_n=len(positive),
            positive_edge_mean_pnl=float(np.mean(edge_pnl)) if edge_pnl else None,
            positive_edge_game_cluster_95=cluster_interval(edge_pnl,[r['gid'] for r in positive]) if edge_pnl else None))
    out=dict(n=len(rows),unmatched=dict(miss),summary=summaries,prices=prices)
    (OUT/'replay_results.json').write_text(json.dumps(out,indent=2))
    with gzip.open(OUT/'replay_rows.jsonl.gz','wt') as f:
        for r in rows:f.write(json.dumps(r)+'\n')
    print('joined',len(rows),'excluded',dict(miss))
    for s in ('nhl','nfl','cfb'):
        rs=[r for r in rows if r['sport']==s]
        print(s,'n',len(rs),'before',metrics([r['issued_model_p'] for r in rs],[r['y'] for r in rs]).get('logloss'),
              'after',metrics([r['after'] for r in rs],[r['y'] for r in rs]).get('logloss'))

if __name__=='__main__':run()
