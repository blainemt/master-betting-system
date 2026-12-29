"""Replay Nov1-4 saved decision packets, preserving timing and scalar outcomes.

Packets are never pooled across capture clocks to manufacture a larger slate.
Strict certification replay and uncertified construction diagnostics are separate.
Only public market GETs may refresh settlements; there is no execution client.
"""
import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, HERE, PT, digest, event_day, key, now, read, stamp, write
from research.megaparlay.capture import PublicClient
from research.megaparlay.build import SLOTS, build, payout_bound, solve, ticket_metrics


def packets():
    sealed=read(ROOT/'research/codex_parlay_strategy_2026-11-04/tickets.json.gz')
    out=[p for p in sealed if '2026-11-01'<=p['date']<='2026-11-04' and p['mode']=='pregame']
    # Nov4 fills were created after the earlier strategy study sealed its input.
    # Read source files, preserve them byte-for-byte, and retain source hashes.
    for path in sorted((ROOT/'data/real_bets').glob('*nov4*legs.json')):
        source=read(path);legs=source.get('legs',[]) if isinstance(source,dict) else source
        if not legs:continue
        if any(x.get('mode')=='live' for x in legs):continue
        p=dict(id=path.stem,source=str(path.relative_to(ROOT)),source_sha256=digest(path),date='2026-11-04',
               mode='pregame',placed_at=None,legs=[],note='saved Nov4 pregame source; complete common decision time not recorded')
        for i,r in enumerate(legs):
            if 'ticker' not in r:continue
            ticker=r['ticker'];match=re.search(r'-\d{2}[A-Z]{3}\d{2}([A-Z0-9]+)',ticker)
            p['legs'].append(dict(ticker=ticker,side=r.get('selection','yes'),key=ticker+':yes',
               player=r.get('player'),team=r.get('team'),description=r.get('leg'),
               league=r.get('sport') or ('nba' if ticker.startswith('KXNBA') else 'nhl' if ticker.startswith('KXNHL') else 'other'),
               game=r.get('game') or (match[1] if match else None),series=ticker.split('-')[0],
               model_p=r.get('p',r.get('calibrated',r.get('model_p'))),model_field='saved_model_p',
               ask=r.get('price',r.get('ask_now',r.get('yes_ask'))),start_utc=r.get('start_utc'),
               event=r.get('event',ticker.rsplit('-',1)[0]),captured_at=r.get('captured_at'),y=None,
               settlement_ts=None,yes_settlement_value=None,source=str(path.relative_to(ROOT))))
        if p['legs']:out.append(p)
    return out


def settlement(m,side):
    # A fractional/DNP scalar is not coerced into a binary win or refund.
    v=m.get('settlement_value_dollars')
    if v is None and m.get('result') in ('yes','no'):
        v=float(m['result']=='yes')
    try:
        v=float(v)
    except (TypeError,ValueError):
        return None
    if m.get('status') not in ('finalized','settled') or not 0<=v<=1:
        return None
    return 1-v if side=='no' else v


def run(out,refresh=True,settlement_cache=None):
    out=Path(out);pp=packets();quotes={};client=PublicClient();failures=[]
    if settlement_cache:
        quotes=read(settlement_cache)
        refresh=False
    if refresh:
        tickers=sorted({l['ticker'] for p in pp for l in p['legs']})
        for offset in range(0,len(tickers),100):
            batch=tickers[offset:offset+100]
            try:
                d,at=client.get('/markets',tickers=','.join(batch),limit=1000)
                quotes.update({m['ticker']:m for m in d.get('markets',[])})
                missing=set(batch)-set(quotes)
                if missing:failures.append(dict(missing=sorted(missing)))
            except Exception as ex:failures.append(dict(offset=offset,error=str(ex)))
    write(out/'settlements.json.gz',quotes);write(out/'receipts.json.gz',client.receipts)
    results=[];daily=defaultdict(list)
    for packet in pp:
        eligible=[];excluded=Counter();all_values=[]
        for i,l in enumerate(packet['legs']):
            m=quotes.get(l['ticker']);v=settlement(m,l.get('side','yes')) if m else l.get('yes_settlement_value')
            if v is None and l.get('y') in (0,1):v=l['y']
            all_values.append(v);p=l.get('model_p');ask=l.get('ask')
            if l.get('side','yes')!='yes':excluded['no_side_legacy_incompatible']+=1;continue
            if not isinstance(p,(float,int)) or not .85<=p<1:excluded['missing_model_or_below85']+=1;continue
            if not isinstance(ask,(float,int)) or not 0<ask<=p or p-ask>.15:excluded['price_value_disagreement']+=1;continue
            if not l.get('game'):excluded['physical_game_unknown']+=1;continue
            if l.get('league') not in ('nba','nhl','nfl'):excluded['unsupported_probability_provenance']+=1;continue
            eligible.append(dict(ticker=l['ticker'],event=l.get('event') or (m or {}).get('event_ticker'),sport=l['league'],game=l['game'],
                game_id=l['league']+':'+event_day(l['ticker'])+':'+l['game'],
                p=p,price=ask,player=l.get('player') or l['ticker'],team=l.get('team') or 'unknown',
                leg=l.get('description') or l['ticker'],start_utc=l.get('start_utc') or '',settlement_value=v,
                certified=False,note='Original saved probability; current-model OOS certification absent'))
        decision=stamp(packet.get('placed_at'))
        # Run the same builder, not a hand-coded assumption about rejection.
        # Missing historical metadata stays missing instead of being backfilled
        # with current statuses, regenerated probabilities or invented clocks.
        strict_rows=[]
        for l in packet['legs']:
            strict_rows.append(dict(ticker=l['ticker'],event=l.get('event') or quotes.get(l['ticker'],{}).get('event_ticker'),player=l.get('player'),team=l.get('team'),
                leg=l.get('description'),game=l.get('game'),start_utc=l.get('start_utc'),sport=l.get('league'),
                p=l.get('model_p'),price=l.get('ask'),selection=l.get('side','yes'),game_id=l.get('game'),
                captured_at=l.get('captured_at'),status=l.get('api_status_at_capture'),certified=False))
        strict=build(strict_rows,out/'strict'/packet['id'],decision,None) if decision else None
        result=dict(id=packet['id'],date=packet['date'],source=packet['source'],
            source_sha256=packet.get('source_sha256') or digest(ROOT/packet['source']),
            original_legs=len(packet['legs']),original_misses=sum(v==0 for v in all_values),
            original_unresolved=sum(v is None for v in all_values),
            original_scalar_product=math.prod(all_values) if all(v is not None for v in all_values) else None,
            original_confirmed_loss=any(v==0 for v in all_values),
            strict_builder_executed=strict is not None,
            strict_missing_clock=decision is None,
            strict_certified_pool=strict['eligible'] if strict else None,
            strict_four_targets=[dict(tag=t['tag'],status=t['status']) for t in strict['tickets']] if strict else 'Not replayable: complete decision clock unavailable',
            strict_pnl_per_four_dollars=0.,uncertified_capacity=payout_bound(eligible),diagnostic_rejections=dict(excluded),diagnostics=[])
        previous={};used=Counter()
        for tag,target,upper in SLOTS:
            pair=tag.split('_')[0];prev=previous.get(pair,[]) if tag.endswith('_B') else []
            legs,why=solve(eligible,target,upper,prev,used)
            if legs is None:
                result['diagnostics'].append(dict(tag=tag,status='infeasible',reason=why));continue
            values=[r['settlement_value'] for r in legs];low=math.prod(v if v is not None else 0 for v in values)
            high=math.prod(v if v is not None else 1 for v in values)
            metric=ticket_metrics(legs);a=math.prod(r['price'] for r in legs)
            result['diagnostics'].append(dict(tag=tag,status='uncertified_historical_diagnostic',
                tickers=[r['ticker'] for r in legs],scalar_value_bounds=[low,high],
                scenario_net_per_dollar80_bounds=[low*.80/a-1,high*.80/a-1],**metric))
            previous[pair]=[r['ticker'] for r in legs];used.update(previous[pair])
        results.append(result);daily[packet['date']].append(result)
    summary=dict(created_at=now(),packets=len(pp),refresh_settlement_failures=failures,
        strict_bets=0,strict_cash_held=True,strict_trading_pnl=0,
        by_date={d:dict(packets=len(rr),original_confirmed_losses=sum(r['original_confirmed_loss'] for r in rr),
                       original_fully_settled=sum(r['original_unresolved']==0 for r in rr),
                       strict_tickets_built=0,strict_return=0,strict_builder_runs=sum(r['strict_builder_executed'] for r in rr),
                       missing_decision_clock=sum(r['strict_missing_clock'] for r in rr),
                       maximum_uncertified_executable70=max((r['uncertified_capacity']['executable70_upper'] or 0) for r in rr),
                       uncertified_target_diagnostics=sum(x['status']=='uncertified_historical_diagnostic' for r in rr for x in r['diagnostics'])) for d,rr in sorted(daily.items())},
        limitations=['These are captured selected-leg packets, not complete contemporaneous market slates.',
          'Snapshots from different clocks are not pooled; absent historical offers are not invented.',
          'Recorded model fields are heterogeneous; uncertified mechanical results are not OOS strategy evidence.',
          'No historical subset maker quote exists; 70/80/90% retention is a scenario before fees.',
          'No-certified-ticket abstention does not show that a hypothetical giant certified ticket would have won.'])
    write(out/'packets.json.gz',results);write(out/'summary.json',summary)
    print(summary,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--offline',action='store_true')
    ap.add_argument('--settlement-cache');a=ap.parse_args();run(a.out,not a.offline,a.settlement_cache)
