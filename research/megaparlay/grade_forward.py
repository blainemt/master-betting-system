"""Append-only grading of an immutable zero-stake forecast ledger.

No reranking, outcome inference from final scores, or execution imports.
Public market GETs are optional; saved settlement caches support offline runs.
"""
import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, digest, now, read, stamp, wilson, write
from research.megaparlay.replay import settlement


def verify_ledger(ledger, lock):
    ledger = Path(ledger)
    for name in ('protocol.json', 'forecasts.json'):
        if digest(ledger/name) != lock['sha256'][name]:
            raise ValueError('Locked ledger changed: '+name)
    protocol, rows = read(ledger/'protocol.json'), read(ledger/'forecasts.json')
    asof = stamp(protocol['decision_asof'])
    sealed = stamp(protocol['sealed_at'])
    if not asof or not sealed or asof > sealed or not rows:
        raise ValueError('Missing or invalid original decision/seal')
    ids = set()
    for r in rows:
        if (r['forecast_id'] != r['policy']+'|'+r['game_id'] or r['policy'] not in protocol['policies']
                or r['forecast_id'] in ids or r.get('result') is not None or r.get('stake_dollars') != 0
                or r.get('certified') is not False or r.get('paper_only') is not True
                or r.get('selection') not in ('yes', 'no')):
            raise ValueError('Invalid immutable zero-stake forecast')
        ids.add(r['forecast_id'])
        start, quote, model = (stamp(r.get(k)) for k in ('start_utc','captured_at','model_generated'))
        if not all((start, quote, model)) or not model <= asof or not quote <= asof <= sealed < start:
            raise ValueError('Forecast was not locked before its game')
        if not isinstance(r.get('p'), (int,float)) or not 0 < r['p'] < 1:
            raise ValueError('Invalid forecast probability')
    if len(rows) != protocol['forecasts'] or len({r['game_id'] for r in rows}) != protocol['independent_games']:
        raise ValueError('Ledger counts changed')
    for policy in {r['policy'] for r in rows}:
        games = [r['game_id'] for r in rows if r['policy'] == policy]
        if len(games) != len(set(games)):
            raise ValueError('Policy repeats a physical game')
    locked_at=stamp(lock.get('locked_at'))
    if not locked_at or locked_at < sealed or locked_at >= min(stamp(r['start_utc']) for r in rows):
        raise ValueError('Ledger lock must follow the seal and precede all selected games')
    return protocol, rows


def lock_ledger(ledger, out):
    ledger = Path(ledger)
    lock = dict(marker='megaparlay_round_3',locked_at=now(),
        sha256={name:digest(ledger/name) for name in ('protocol.json','forecasts.json')},
        original_ledger=str(ledger),note='Locks original rows and decisions; never creates replacement forecasts.')
    _, rows = verify_ledger(ledger,lock)
    protocol=read(ledger/'protocol.json')
    lock['source_artifacts_verified']={}
    for source,expected in protocol['artifacts'].items():
        p=ROOT/source
        if digest(p)!=expected:raise ValueError('Original forecast source changed: '+source)
        lock['source_artifacts_verified'][source]=expected
    if stamp(lock['locked_at']) >= min(stamp(r['start_utc']) for r in rows):
        raise ValueError('An initial lock must be created before all selected games')
    write(out,lock)
    return lock


def grade_rows(rows, markets):
    grades=[]
    for r in rows:
        m=markets.get(r['ticker'])
        if m and (m.get('ticker') != r['ticker'] or m.get('event_ticker') != r['event']):
            raise ValueError('Settlement market identity mismatch')
        value=settlement(m,r['selection']) if m else None
        # A contradictory final response is corrupt evidence, not a win.
        if m and m.get('status') in ('finalized','settled') and m.get('result') in ('yes','no'):
            scalar=m.get('settlement_value_dollars')
            if scalar is not None:
                try: scalar=float(scalar)
                except (ValueError,TypeError): raise ValueError('Invalid final scalar')
                if scalar in (0,1) and scalar != float(m['result']=='yes'):
                    raise ValueError('Contradictory final binary settlement')
        state = ('missing' if m is None else 'pending') if value is None else (
            'binary' if value in (0,1) else 'fractional')
        grades.append(dict(forecast_id=r['forecast_id'],ticker=r['ticker'],event=r['event'],
            policy=r['policy'],game_id=r['game_id'],sport=r['sport'],market=r['market'],
            probability_source=r['probability_source'],model_version=r.get('model_version'),
            p=r['p'],price=r['price'],state=state,selected_settlement_value=value,
            market_status=m.get('status') if m else None,
            y=int(value) if state=='binary' else None))
    return grades


def summarize(grades):
    groups=defaultdict(list)
    for r in grades:
        # Exact family and model source remain separate from all-policy summaries.
        key=(r['policy'],r['sport'],r['market'],r['probability_source'],r['model_version'])
        groups[key].append(r)
    cells=[]
    for key,rr in sorted(groups.items(),key=lambda item:str(item[0])):
        binary=[r for r in rr if r['state']=='binary']
        n=len(binary);w=sum(r['y'] for r in binary)
        cells.append(dict(policy=key[0],sport=key[1],market=key[2],probability_source=key[3],model_version=key[4],
            forecasts=len(rr),physical_games=len({r['game_id'] for r in rr}),states=dict(Counter(r['state'] for r in rr)),
            binary_games=n,wins=w,hit_rate=w/n if n else None,wilson95=wilson(w,n) if n else None,
            mean_stated_p=sum(r['p'] for r in binary)/n if n else None,
            log_loss=-sum(r['y']*math.log(r['p'])+(1-r['y'])*math.log1p(-r['p']) for r in binary)/n if n else None,
            unknowns_and_fractionals_as_losses_sensitivity=w/len(rr),
            fractional_values=[r['selected_settlement_value'] for r in rr if r['state']=='fractional'],
            certified=False))
    return dict(cells=cells,physical_games=len({r['game_id'] for r in grades}),
        unique_contracts=len({r['ticker'] for r in grades}),policy_copies=len(grades),
        states=dict(Counter(r['state'] for r in grades)),certified=0,promoted=False,
        note='Policies and cells overlap; never sum trials. Scalar fractions are not binary wins, refunds, or inferred PnL. Unknowns-as-loss is sensitivity, not the observed hit rate.',
        realized_pnl=None,clv=None,orders=0,rfqs=0,stake_dollars=0)


def run(ledger,lock_path,out,cache=None):
    ledger,out=Path(ledger),Path(out)
    lock=read(lock_path);protocol,rows=verify_ledger(ledger,lock)
    receipts=[];failures=[];markets={}
    if cache:
        markets=read(cache)
    else:
        from research.megaparlay.capture import PublicClient
        client=PublicClient()
        tickers=sorted({r['ticker'] for r in rows})
        for offset in range(0,len(tickers),100):
            batch=tickers[offset:offset+100]
            try:
                d,at=client.get('/markets',tickers=','.join(batch),limit=1000)
                seen=set()
                for m in d.get('markets',[]):
                    if m['ticker'] in seen:raise ValueError('Duplicate market in response')
                    seen.add(m['ticker']);markets[m['ticker']]=dict(m,_retrieved_at=at)
                if set(batch)-seen:failures.append(dict(missing=sorted(set(batch)-seen)))
            except Exception as ex:
                failures.append(dict(tickers=batch,error=str(ex)))
        receipts=client.receipts
    grades=grade_rows(rows,markets)
    write(out/'settlements.json.gz',markets)
    write(out/'receipts.json',receipts)
    write(out/'grades.json',grades)
    result=dict(marker='megaparlay_round_3',graded_at=now(),ledger_lock=lock,
        code_sha256=digest(__file__),
        source_hashes={str(p):digest(p) for p in [ledger/'protocol.json',ledger/'forecasts.json',Path(lock_path)]},
        cache_sha256=digest(cache) if cache else None,public_get_failures=failures,
        original_decision_asof=protocol['decision_asof'],**summarize(grades))
    write(out/'summary.json',result)
    print({k:result[k] for k in ('physical_games','unique_contracts','states','promoted')},flush=True)
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--ledger',required=True)
    ap.add_argument('--lock',required=True);ap.add_argument('--out')
    ap.add_argument('--create-lock',action='store_true');ap.add_argument('--settlement-cache')
    a=ap.parse_args()
    if a.create_lock:lock_ledger(a.ledger,a.lock)
    else:
        if not a.out:ap.error('--out required for grading')
        run(a.ledger,a.lock,a.out,a.settlement_cache)
