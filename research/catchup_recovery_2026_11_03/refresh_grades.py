"""Append a new current official Kalshi readout; never rewrite an earlier grade."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];sys.path.insert(0,str(ROOT))
from research.catchup_recovery_2026_11_03.grade import get,save


def main():
    src=HERE/'grading_v2';out=HERE/'grading_v3';out.mkdir(exist_ok=False)
    data=json.loads((src/'kalshi_grades.json').read_text())
    tickers={r['ticker'] for t in data['tickets'] for r in t['legs'] if r['result']=='pending'}
    tickers.update(t['receipt']['market'] for t in data['tickets'] if t['official_parent_result'] is None)
    def fetch(t):return t,get('https://api.elections.kalshi.com/trade-api/v2/markets/'+t,out/'kalshi'/f'{t}.json').get('market',{})
    with ThreadPoolExecutor(max_workers=6) as pool:markets=dict(pool.map(fetch,sorted(tickers)))
    for t in data['tickets']:
        for r in t['legs']:
            m=markets.get(r['ticker'],{})
            if m.get('ticker')==r['ticker'] and m.get('status') in ('settled','finalized'):
                v=m.get('result');r['result']=('win' if v==r.get('side','yes') else 'loss') if v in ('yes','no') else 'scalar' if v=='scalar' else 'pending'
                r['settlement_value']=m.get('settlement_value_dollars');r['official_status']=m.get('status')
                r['refresh_evidence']=str((out/'kalshi'/f"{r['ticker']}.json").relative_to(ROOT))
        t['counts']=dict(Counter(r['result'] for r in t['legs']))
        t['losing_legs']=[r['ticker'] for r in t['legs'] if r['result']=='loss']
        receipt=t['receipt'];m=markets.get(receipt['market'],{})
        if m.get('ticker')==receipt['market'] and m.get('status') in ('settled','finalized'):
            v=m.get('result');t['official_parent_result']=v
            scalar=m.get('settlement_value_dollars',1 if v=='yes' else 0 if v=='no' else None)
            if scalar is not None:
                t['official_payout']=float(scalar)*receipt['contracts']
                t['profit_at_saved_stake']=t['official_payout']-receipt['stake']
                t['profit_including_fees']=t['profit_at_saved_stake'] if 'fees' in receipt else None
        t['status']=('loss' if t['official_parent_result']=='no' else 'win' if t['official_parent_result']=='yes' else 'scalar') if t['official_parent_result'] else 'loss' if t['counts'].get('loss') else 'pending'
        print(t['tag'],t['status'],t['counts'],flush=True)
    data['generated_at']=datetime.now(timezone.utc).isoformat()
    save(out/'kalshi_grades.json',data);save(out/'kalshi_legs.json',[r for t in data['tickets'] for r in t['legs']])


if __name__=='__main__':main()
