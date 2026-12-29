"""Grade retained Nov 3 fills even when the legacy app importer lacks that sport.

Exact public contracts govern settlement. Unsupported identities are retained in
this derived ledger; no invented app event or model probability is inserted.
"""
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from recorder.http import Client
from models.real_kalshi import official_payout
from scripts.daily_settlements_20261104 import receipts

OUT = ROOT / 'data/iteration'


def main():
    c = sqlite3.connect(ROOT/'data/snapshots.db', timeout=120)
    client = Client(limit=180, backoff=c)
    saved = OUT/'real_receipt_results_2026-11-04.json'
    doc = json.loads(saved.read_text()) if saved.exists() else dict(markets={}, errors={})
    entries = [r for r in receipts() if 'kalshi_nov3' in r['source']]
    def market(ticker):
        row=c.execute('SELECT body FROM kalshi_alt_cache WHERE key=?',('settlement:'+ticker,)).fetchone()
        m=json.loads(row[0]) if row else doc['markets'].get(ticker,{})
        if m.get('ticker')!=ticker or m.get('status') not in ('settled','finalized'):
            try:
                m=client.json('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker)['market']
                if m.get('ticker')!=ticker: raise ValueError('response ticker mismatch')
                doc['errors'].pop(ticker,None)
            except Exception as ex:
                doc['errors'][ticker]=str(ex)
        doc['markets'][ticker]=m
        if m.get('ticker')==ticker and m.get('status') in ('settled','finalized'):
            with c:c.execute('INSERT OR REPLACE INTO kalshi_alt_cache VALUES(?,?,?)',('settlement:'+ticker,json.dumps(m),datetime.now(timezone.utc).isoformat()))
        saved.write_text(json.dumps(doc,indent=2)+'\n')
        return m
    results=[]
    for entry in entries:
        official=market(entry['market_ticker'])
        payout=official_payout(entry,official)
        legs=[]
        for source in entry['legs']:
            ticker=source.get('ticker',source.get('kalshi_ticker'))
            m=market(ticker)
            side=source.get('side','yes')
            result=('win' if (m['result']=='yes')==(side=='yes') else 'loss') if m.get('status') in ('settled','finalized') and m.get('result') in ('yes','no') else 'scalar' if m.get('status') in ('settled','finalized') and m.get('result')=='scalar' else 'pending'
            # Generic p/p_input in these files is explicitly a market fallback.
            # Only a separately recorded model field with model provenance may count.
            provenance=source.get('probability_source','unproven; generic p is market-derived')
            raw=source.get('raw_model_p',source.get('model_p'))
            if 'market' in provenance.lower(): raw=None
            legs.append(dict(source=source,ticker=ticker,selection=side,result=result,
                             model_prob=raw,calibrated_prob=None,book_prob=None,
                             market_ask=source.get('ask_now',source.get('price')),probability_source=provenance,
                             actual=None,actual_outcome=m.get('result'),official_title=m.get('title'),
                             root_cause='market qualification' if result=='loss' and raw is None else 'noise' if result=='loss' else None,
                             evidence='Exact venue contract settlement; no independent model forecast saved for this mixed-sport game-line stack.' if raw is None else 'Exact venue contract settlement; single outcome does not establish bias.'))
        results.append(dict(tag=entry.get('execution_tag'),order_id=entry['id'],source=entry['source'],
                            market_ticker=entry['market_ticker'],placed_at=entry['placed_at'],stake=entry['stake'],fees=entry.get('fees'),
                            payout=payout,pnl=None if payout is None else payout-entry['stake'],
                            status=official.get('status'),official_result=official.get('result'),n_legs=len(legs),
                            counts=dict(Counter(l['result'] for l in legs)),legs=legs,
                            app_imported=False,import_note='Legacy importer does not support all college/half/team-total contracts; graded here without synthesizing app identities.'))
        print(results[-1]['tag'],results[-1]['counts'],'official',official.get('status'),official.get('result'),'P&L',results[-1]['pnl'],flush=True)
    doc.update(at=datetime.now(timezone.utc).isoformat(),results=results,
               totals=dict(tickets=len(results),settled=sum(r['payout'] is not None for r in results),
                           stake=sum(r['stake'] for r in results),settled_stake=sum(r['stake'] for r in results if r['payout'] is not None),
                           return_known=sum(r['payout'] for r in results if r['payout'] is not None),
                           pnl_known=sum(r['pnl'] for r in results if r['pnl'] is not None)),
               note='Fills placed Nov 3 include Nov 4 games. Future legs remain pending. All generic p fields in these stacks are excluded from OUR MODEL reliability. No order endpoints used.')
    saved.write_text(json.dumps(doc,indent=2)+'\n')


if __name__=='__main__':main()
