"""Append public settlements to the forward paper ledger, without changing flags."""
import argparse
from pathlib import Path
from urllib.parse import urlencode
from common import ROOT, API, epoch, public_get, save, stamp, wilson
from detect import append_log
from analyze import settlement
import json


def outcome_record(flag,market):
    """Keep native YES settlement and purchased-side outcome separate."""
    side=flag.get('side','yes')
    if side not in ('yes','no'):raise ValueError('Unsupported flag side')
    yes=settlement(market)
    value=market.get('settlement_value_dollars')
    try:
        value=float(value)
        if not 0<=value<=1:value=None
    except (ValueError,TypeError):value=None
    return dict(kind='settlement',flag_id=flag['flag_id'],ticker=flag['ticker'],side=side,
        graded_at=stamp(),result=market.get('result'),settlement_value=market.get('settlement_value_dollars'),
        native_yes_y=yes,y=(yes if side=='yes' else 1-yes) if yes is not None else None,
        side_payout=(value if side=='yes' else 1-value) if value is not None else None,
        paper_only=True,order_ready=False)


def group_summary(flags,graded,qualified):
    # Identity includes side. Append order is not a reason to replace an earlier
    # prospective observation with a later favorable flag.
    first={}
    for flag in sorted(flags.values(),key=lambda r:(epoch(r.get('observed_at')) or epoch(r.get('quote_at')) or float('inf'),r['flag_id'])):
        if bool(flag.get('qualified'))==qualified:
            first.setdefault((flag['ticker'],flag.get('side','yes')),flag)
    def summarize(values):
        rows=[graded[r['flag_id']] for r in values if r['flag_id'] in graded]
        binary=[r for r in rows if r['y'] is not None];n=len(binary);w=sum(r['y'] for r in binary)
        games={}
        for flag in sorted(values,key=lambda r:(r['ticker'],r.get('side','yes'),r['flag_id'])):
            if flag.get('game_key'):games.setdefault(flag['game_key'],flag)
        game_binary=[graded[r['flag_id']] for r in games.values() if r['flag_id'] in graded and graded[r['flag_id']]['y'] is not None]
        return dict(unique_contracts=len(values),unique_contract_sides=len(values),
            distinct_native_contracts=len({r['ticker'] for r in values}),settled_binary=n,wins=w,
            hit_rate=w/n if n else None,wilson95=wilson(w,n),
            scalar_or_unknown_final=len(rows)-n,pending=len(values)-len(rows),
            independent_games_n=len(game_binary),independent_games_wins=sum(r['y'] for r in game_binary),
            independent_games_wilson95=wilson(sum(r['y'] for r in game_binary),len(game_binary)))
    values=list(first.values());out=summarize(values)
    out['by_side']={side:summarize([r for r in values if r.get('side','yes')==side]) for side in ('yes','no')}
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--log',type=Path,default=ROOT/'research/paper_trading/coinflip_log.jsonl')
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    if args.output.exists():raise FileExistsError('Keep previous grading snapshots')
    flags={};graded={}
    with args.log.open() as stream:
        for line in stream:
            r=json.loads(line)
            if r.get('kind')=='flag':flags[r['flag_id']]=r
            elif r.get('kind')=='settlement':graded[r['flag_id']]=r
    pending=[r for fid,r in flags.items() if fid not in graded]
    tickers=sorted({r['ticker'] for r in pending});markets={};receipts=[]
    for i in range(0,len(tickers),75):
        d,receipt=public_get(API+'/markets?'+urlencode(dict(tickers=','.join(tickers[i:i+75]),limit=100)))
        receipts.append(receipt)
        markets.update({m['ticker']:m for m in d.get('markets',[])})
    records=[]
    for r in pending:
        m=markets.get(r['ticker'],{})
        # Scalar settlement is recorded as such, never called YES or silently dropped.
        if m.get('status') not in ('settled','finalized'):continue
        rec=outcome_record(r,m)
        records.append(rec);graded[r['flag_id']]=rec
    append_log(args.log,records)
    groups={str(qualified):group_summary(flags,graded,qualified) for qualified in (False,True)}
    result=dict(generated_at=stamp(),paper_only=True,order_ready=False,new_settlements=len(records),
                groups_by_qualified=groups,requests=receipts)
    save(args.output,result);print(json.dumps(result,indent=2))


if __name__=='__main__':main()
