"""Grade retained Nov 4 fills even when the legacy app importer lacks that sport.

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
from models.real_kalshi import official_payout, superseded_receipts
from scripts.daily_settlements_20261105 import receipts

OUT = ROOT / 'data/iteration'


def model_probability(source):
    """Admit explicit independent model artifacts; never interpret generic p."""
    provenance = source.get('probability_source', '')
    independent = provenance.startswith(('joint-team-scores-recovery-v1,',
        'nba production selected PMF +', 'nhl production selected PMF +',
        'cbb_round_4_retained_paper;'))
    return source.get('raw_model_p', source.get('raw_p', source.get('p_raw', source.get('model_p')))) if independent else None


def main():
    c = sqlite3.connect(ROOT/'data/snapshots.db', timeout=120)
    client = Client(limit=350, backoff=c)
    saved = OUT/'real_receipt_results_2026-11-05.json'
    doc = json.loads(saved.read_text()) if saved.exists() else dict(markets={}, errors={})
    entries = receipts()
    superseded = superseded_receipts(entries)
    entries = [r for r in entries if r['id'] not in superseded]
    legacy = json.loads((ROOT/'research/nov4_kalshi_legs_graded.json').read_text())
    master=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);master.row_factory=sqlite3.Row
    from scripts.daily_dabble_20261105 import Evidence, stat_value
    evidence=Evidence(False)
    def actual(source):
        e=master.execute('SELECT * FROM events WHERE event_id=?',(source.get('event_id'),)).fetchone()
        if not e or not e['completed']:return None
        kind=source.get('kind',source.get('market'))
        if kind=='PROP':
            box=evidence.get(source.get('sport'),source.get('event_id'))
            return stat_value(box,source.get('sport'),source.get('player'),source.get('market','').removeprefix('player_')) if box else None
        if e['home_score'] is None or e['away_score'] is None:return None
        if kind=='TOTAL':return e['home_score']+e['away_score']
        home=source.get('team') in (e['home_abbr'],e['home'])
        away=source.get('team') in (e['away_abbr'],e['away'])
        if kind=='TEAM_TOTAL' and (home or away):return e['home_score'] if home else e['away_score']
        if kind in ('SPREAD','ML') and (home or away):return (e['home_score']-e['away_score'])*(1 if home else -1)
        return None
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
        old_grades=legacy.get(str(ROOT/('data/real_bets/kalshi_'+str(entry.get('execution_tag','')).lower()+'_legs.json')),[])
        for index,source in enumerate(entry['legs']):
            ticker=source.get('ticker',source.get('kalshi_ticker'))
            m=market(ticker)
            side=source.get('side',source.get('selection','yes'))
            result=('win' if (m['result']=='yes')==(side=='yes') else 'loss') if m.get('status') in ('settled','finalized') and m.get('result') in ('yes','no') else 'scalar' if m.get('status') in ('settled','finalized') and m.get('result')=='scalar' else 'pending'
            # Generic p/p_input in these files is explicitly a market fallback.
            # Only a separately recorded model field with model provenance may count.
            provenance=source.get('probability_source','unproven; generic p is market-derived')
            raw=model_probability(source)
            previous=old_grades[index][3] if index<len(old_grades) else None
            legs.append(dict(source=source,ticker=ticker,selection=side,result=result,
                             model_prob=raw,calibrated_prob=source.get('p_cal',source.get('model_p')) if raw is not None else None,saved_model_p=source.get('model_p'),
                             book_prob=source.get('market_nv'),previous_nov4_grade=previous,
                             previous_grade_disagrees=bool(previous and m.get('result') in ('yes','no') and previous!=m['result']),
                             market_ask=source.get('ask_now',source.get('price')),probability_source=provenance,
                             actual=actual(source),actual_outcome=m.get('result'),official_title=m.get('title'),
                             root_cause='market qualification' if result=='loss' and raw is None else 'noise' if result=='loss' else None,
                             evidence='Exact venue contract settlement; no independently sourced model field saved.' if raw is None else 'Exact venue contract settlement; saved raw and research-calibrated model values remain separate. A miss alone does not establish bias.'))
        results.append(dict(tag=entry.get('execution_tag'),order_id=entry['id'],source=entry['source'],
                            market_ticker=entry['market_ticker'],placed_at=entry['placed_at'],stake=entry['stake'],fees=entry.get('fees'),
                            payout=payout,pnl=None if payout is None else payout-entry['stake'],
                            status=official.get('status'),official_result=official.get('result'),n_legs=len(legs),
                            counts=dict(Counter(l['result'] for l in legs)),legs=legs,
                            app_imported=False,import_note='Legacy importer does not support all college/half/team-total contracts; graded here without synthesizing app identities.'))
        print(results[-1]['tag'],results[-1]['counts'],'official',official.get('status'),official.get('result'),'P&L',results[-1]['pnl'],flush=True)
    nov4=[r for r in results if 'kalshi_nov4' in r['source']]
    doc.update(at=datetime.now(timezone.utc).isoformat(),results=results,nov4_results=nov4,superseded_receipt_ids=sorted(superseded),
               totals=dict(tickets=len(results),settled=sum(r['payout'] is not None for r in results),
                           stake=sum(r['stake'] for r in results),settled_stake=sum(r['stake'] for r in results if r['payout'] is not None),
                           return_known=sum(r['payout'] for r in results if r['payout'] is not None),
                           pnl_known=sum(r['pnl'] for r in results if r['pnl'] is not None)),
               nov4_totals=dict(tickets=len(nov4),settled=sum(r['payout'] is not None for r in nov4),stake=sum(r['stake'] for r in nov4),
                                return_known=sum(r['payout'] for r in nov4 if r['payout'] is not None),pnl_known=sum(r['pnl'] for r in nov4 if r['pnl'] is not None)),
               reused_grading_source='research/nov4_kalshi_legs_graded.json; blank or stale leg results refreshed against exact official ticker',
               note='All retained confirmed receipts, including earlier legs. Generic/market-derived p excluded from model reliability. Raw game-score models and research calibration recorded separately. No order endpoints used.')
    saved.write_text(json.dumps(doc,indent=2)+'\n')


if __name__=='__main__':main()
