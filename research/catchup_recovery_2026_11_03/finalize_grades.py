"""Reconcile heterogeneous receipt schemas and CFB grading into new v2 files.

Reuses immutable v1 GET evidence; queries missing finalized parent markets only.
"""
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT))
from research.catchup_recovery_2026_11_03.grade import save,get
from research.dabble_tracking import grade_dabble as d


def main():
    src=HERE/'grading_v1'; out=HERE/'grading_v2'
    out.mkdir(exist_ok=False)
    data=json.loads((src/'kalshi_grades.json').read_text())
    for t in data['tickets']:
        p=ROOT/t['receipt_path']
        raw=json.loads(p.read_text())
        if isinstance(raw,list):
            receipt=next(r for r in raw if r['tag']==t['tag'])
        else:
            receipt=raw.get('receipt',raw)
        receipt=dict(receipt)
        receipt.setdefault('tag',Path(t['path']).stem.removeprefix('kalshi_').removesuffix('_legs'))
        receipt.setdefault('yes_price',receipt.get('price'))
        t['receipt']=receipt; t['tag']=receipt['tag']
        market=receipt.get('market')
        cached=src/'kalshi'/f'{market}.json'
        parent=json.loads(cached.read_text()).get('market',{}) if cached.exists() else get('https://api.elections.kalshi.com/trade-api/v2/markets/'+market,out/'kalshi'/f'{market}.json').get('market',{})
        final=parent.get('ticker')==market and parent.get('status') in ('settled','finalized')
        t['official_parent_result']=parent.get('result') if final else None
        value=parent.get('settlement_value_dollars') if final else None
        if value is None and final and parent.get('result') in ('yes','no'):
            value=int(parent['result']=='yes')
        t['official_payout']=float(value)*receipt['contracts'] if value is not None else None
        # The two post-interrupt fills record stake rounded to cents without a
        # separate fee receipt. Do not label those amounts fee-inclusive.
        t['cost_basis_status']='receipt stake includes fees' if 'fees' in receipt else 'rounded saved stake; separate fees unknown'
        t['profit_including_fees']=t['official_payout']-receipt['stake'] if t['official_payout'] is not None and 'fees' in receipt else None
        t['profit_at_saved_stake']=t['official_payout']-receipt['stake'] if t['official_payout'] is not None else None
        t['status']=('loss' if parent['result']=='no' else 'win' if parent['result']=='yes' else 'scalar') if final and parent.get('result') else 'loss' if t['counts'].get('loss') else 'pending'
        t['receipt_leg_count_matches']=receipt['n_legs']==len(t['legs']) if 'n_legs' in receipt else None
        t['posted_multiplier']=1/receipt['prod_ask'] if receipt.get('prod_ask') else None
        t['actual_prefee_multiplier']=1/receipt['yes_price'] if receipt.get('yes_price') else None
        t['actual_allin_multiplier']=receipt['contracts']/receipt['stake'] if 'fees' in receipt else None
        t['maker_fraction_of_posted']=receipt['prod_ask']/receipt['yes_price'] if receipt.get('prod_ask') and receipt.get('yes_price') else None
        for r in t['legs']:
            r['ticket']=t['tag']
        print(t['tag'],t['status'],t['counts'],t['official_payout'])
    data['generated_at']=datetime.now(timezone.utc).isoformat()
    save(out/'kalshi_grades.json',data)
    save(out/'kalshi_legs.json',[r for t in data['tickets'] for r in t['legs']])
    ledger=json.loads((src/'dabble_legs.json').read_text())
    for row in ledger:
        if row['league']=='cfb' and row.get('event_id'):
            path=src/'espn'/f"cfb_{row['event_id']}.json"
            if path.exists():
                row.update(d.grade_pick(row,json.loads(path.read_text())))
                row['box_source']=str(path.relative_to(ROOT))
    payouts=json.loads((ROOT/'data/dabble_payouts.json').read_text())
    summary=json.loads((src/'dabble_grades.json').read_text())
    byslip={}
    for path in (ROOT/'research/dabble_tracking/slips').glob('*.json'):
        slip=json.loads(path.read_text()); slip.setdefault('title',slip['slip_id']);slip.setdefault('source',str(path.relative_to(ROOT)))
        rows=[r for r in ledger if r['slip_id']==slip['slip_id']]
        s=d.summarize(slip,rows,payouts)
        s['source_file']=str(path.relative_to(ROOT))
        if path.name.endswith('delivered16b.json'):
            s['placement_uncertainty']='11-leg manifest; exact final 7-leg subset unavailable. Accuracy is delivered-manifest only, not verified placed ROI.'
            # Report all possible 7-leg subsets, without choosing winners after
            # the fact or counting scenarios as additional delivered picks.
            w,l=s['counts'].get('win',0),s['counts'].get('loss',0)
            s['seven_leg_scenario']={'identity':'unknown','possible_wins':[max(0,7-l),min(7,w)],'actual_payout':None}
        byslip[s['slip_id']]=s
    summary['slips']=[byslip[s['slip_id']] for s in summary['slips']]
    delivered=[r for r in ledger if '2026-10-25'<=r['date']<='2026-11-03' and r['cohort']=='delivered' and r.get('period','full_game')=='full_game']
    unique=list({d.contract_key(r):r for r in delivered}.values())
    be=d.break_even(payouts,16)
    summary['unique_delivered']=d.stats(unique,be);summary['scorecard']=d.scorecard(unique,be)
    # Exclude inferred adjusted/shield/boost goal lines from the standard
    # normal-payout evidence. Preserve their delivered accuracy separately.
    standard=[r for r in unique if not (r.get('payout_tier_inferred',{}).get('multiplier') not in (None,1.0))]
    summary['standard_payout_delivered_scorecard']=d.scorecard(standard,be)
    summary['generated_at']=datetime.now(timezone.utc).isoformat()
    for venue in ['Dabble','Kalshi']:
        raw=src/f'normal_line_{venue.lower()}_rows.json'
        rows=json.loads(raw.read_text()) if raw.exists() else json.loads(gzip.decompress(raw.with_suffix('.json.gz').read_bytes()))
        summary['normal_line_comparisons'][venue]=d.scorecard(rows,be)
        (out/f'normal_line_{venue.lower()}_rows.json.gz').write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    save(out/'dabble_grades.json',summary);save(out/'dabble_legs.json',ledger)


if __name__=='__main__':
    main()
