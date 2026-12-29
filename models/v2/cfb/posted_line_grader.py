"""Prospective posted-CFB-line grading. Pure, no fetches or persistent writes.

Input quotes use exact ESPN player/event IDs, half-point strike, snapshot time,
start time and source receipt. Forecasts must have been saved by quote time;
features/training strictly earlier PT dates. No name-only or nearest-strike joins.
"""
import math
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')


def instant(value):
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None: raise ValueError('timezone required')
    return dt.astimezone(timezone.utc)


def over_probability(distribution,line):
    """Exact current runtime quantile convention; half-point contracts only."""
    line=float(line)
    if not math.isfinite(line) or not (line*2).is_integer() or line.is_integer():
        raise ValueError('half-point strike required; integer push model not certified')
    pmf=distribution.get('pmf')
    if pmf:
        if any(not math.isfinite(v) or v<0 for v in pmf) or abs(sum(pmf)-1)>1e-3:
            raise ValueError('invalid PMF')
        return max(0.,min(1.,1-sum(pmf[:max(0,math.floor(line)+1)])))
    q=distribution.get('quantiles')
    if not q or any(not math.isfinite(v) for v in q) or sorted(q)!=q:
        raise ValueError('ordered finite quantiles required')
    return max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=line for v in q)+.5)/(len(q)+1)))


def grade(quotes,forecasts,outcomes):
    """Grade earliest quote per source/event/player/market/strike; both sides.

    quotes: event_id, player_id, market, line, fetched_at, start_utc,
      source, source_receipt, sport='cfb', pregame=True.
    forecasts: event_id, player_id, market, generated, features_asof,
      train_max_date, distribution, model_incumbent, model_version.
    outcomes: event_id, player_id, market, actual, completed=True, void=False.
    Returns rows and counted exclusion reasons; unavailable ≠ a loss or zero.
    """
    excluded=Counter();preds={};actuals={}
    for f in forecasts:
        k=tuple(str(f.get(x,'')) for x in ['event_id','player_id','market'])
        preds.setdefault(k,[]).append(f)
    for o in outcomes:
        k=tuple(str(o.get(x,'')) for x in ['event_id','player_id','market'])
        if k in actuals and actuals[k]!=o: raise ValueError('conflicting outcome identities')
        actuals[k]=o
    earliest={}
    for q in quotes:
        try:
            if str(q.get('sport','')).lower() not in ('cfb','ncaaf','americanfootball_ncaaf'):
                raise ValueError('explicit CFB sport required')
            if q.get('pregame') is not True or not q.get('source_receipt') or not q.get('source'):
                raise ValueError('pregame receipt required')
            if not all(q.get(x) for x in ['event_id','player_id','market']): raise ValueError('exact identity required')
            fetched=instant(q['fetched_at']);start=instant(q['start_utc'])
            if fetched>=start: raise ValueError('quote not pregame')
            line=float(q['line'])
            if not math.isfinite(line) or not (line*2).is_integer():raise ValueError('unsupported strike')
            k=tuple(str(q[x]) for x in ['source','event_id','player_id','market'])+(line,)
            if k not in earliest or fetched<instant(earliest[k]['fetched_at']):earliest[k]=q
        except (ValueError,TypeError,KeyError,AttributeError) as e:excluded[str(e)]+=1
    rows=[]
    for q in earliest.values():
        key=tuple(str(q[x]) for x in ['event_id','player_id','market']);o=actuals.get(key)
        if not o or not o.get('completed'):excluded['unresolved outcome']+=1;continue
        if o.get('void'):excluded['void/DNP']+=1;continue
        try:
            start=instant(q['start_utc']);date=start.astimezone(PT).date().isoformat();cutoff=instant(q['fetched_at'])
            usable=[f for f in preds.get(key,[]) if instant(f['generated'])<=cutoff and f['features_asof']<date and f['train_max_date']<date]
            if not usable:excluded['no timestamped prior-date forecast by quote time']+=1;continue
            f=max(usable,key=lambda f:instant(f['generated']))
            value=float(o['actual']);line=float(q['line'])
            if not math.isfinite(value):raise ValueError('invalid outcome')
            if value==line:excluded['push']+=1;continue
            p=over_probability(f['distribution'],line);b=over_probability(f['model_incumbent'],line)
            rows.append(dict(game_id=key[0],player_id=key[1],market=key[2],date=date,strike=line,actual=value,truth=int(value>line),incumbent=b,candidate=p,More=p,Less=1-p,generated=f['generated'],train_max_date=f['train_max_date'],features_asof=f['features_asof'],quote_at=q['fetched_at'],source=q['source'],source_receipt=q['source_receipt'],model_version=f.get('model_version'),market_p=q.get('market_p'),admitted_to_picks=False))
        except (ValueError,TypeError,KeyError,AttributeError) as e:excluded[str(e)]+=1
    return {'rows':rows,'excluded':dict(excluded),'promotion':False}


def report(result):
    from models.v2.nfl.v4_metrics import evaluate
    import pandas as pd
    rows=result['rows']
    # Earliest quote across sources for proper-score denominator, no book pseudo-replication.
    d=pd.DataFrame(rows)
    if not len(d):return {'n':0,'games':0,'excluded':result['excluded'],'promotion':False}
    d=d.sort_values('quote_at').drop_duplicates(['game_id','player_id','market','strike'])
    output={'model_vs_incumbent':evaluate(d,after='candidate',affected=False,seed=10302026),'excluded':result['excluded'],'promotion':False}
    market=d[d.market_p.notna()].copy()
    if len(market):output['model_vs_market']=evaluate(market,before='market_p',after='candidate',affected=False,seed=10302026)
    return output


def main():
    """CLI emits report to stdout; caller chooses a NEW audit destination."""
    import argparse,json
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quotes',type=Path,required=True)
    parser.add_argument('--forecasts',type=Path,required=True)
    parser.add_argument('--outcomes',type=Path,required=True)
    args=parser.parse_args()
    def read(path):return [json.loads(s) for s in path.read_text().splitlines() if s.strip()]
    result=grade(read(args.quotes),read(args.forecasts),read(args.outcomes))
    print(json.dumps({'grading':result,'metrics':report(result)},indent=2,allow_nan=False))


if __name__=='__main__':main()
