"""Every delivered-slip miss, archived models/books, and normal-strike side rates."""
import csv
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['SCHEDULER']='0'
from scripts import fit_cal_blend as fc
from scripts.model_reliability import model_source
from scripts.postmortem_boxlib import games, nba_expected
from models.harness import norm_name
from scripts.daily_dabble_20261112 import Evidence, contract_key, scorecard, break_even

OUT=ROOT/'data/iteration'


def number(value):
    return float(value) if value not in (None,'') else None


def main():
    summary=json.loads((OUT/'dabble_2026-11-12/dabble_slips_summary.json').read_text())
    ledger=list(csv.DictReader((OUT/'dabble_2026-11-12/dabble_ledger.csv').open()))
    source={}
    for path in (ROOT/'research/dabble_tracking/slips').glob('*.json'):
        slip=json.loads(path.read_text())
        for i,row in enumerate(slip['legs'],1):source[(slip.get('slip_id',path.stem),str(i))]=row
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120)
    c.row_factory=sqlite3.Row
    picks={str(r['id']):dict(r) for r in c.execute('SELECT id,flags,entry_snapshot_json,ranking_source,start_utc,shown_at,model_prob,market_nv,close_fair FROM pick_log')}
    history=fc.load()
    fits={date:fc.fit([r for r in history if r['slate']<date]) for date in sorted({r['date'] for r in ledger})}
    evidence=Evidence(False)
    boxes={}
    for row in ledger:
        eid=row['event_id']
        if eid and eid not in boxes:
            box=evidence.get(row['league'],eid)
            if box:
                # Compact final evidence intentionally omits display-only detail.
                box['header']['competitions'][0]['status']['type'].setdefault('detail','Final')
                boxes.update(games({eid:box}))
    rows=[]
    for row in ledger:
        original=source[(row['slip_id'],row['leg_number'])]
        pick=picks.get(row['pick_log_id'],{})
        if pick and (not model_source(pick) or not pick.get('start_utc') or pick['shown_at']>=pick['start_utc']):pick={}
        raw=next((original[k] for k in ('raw_model_p','model_prob','model_p','hit_prob') if original.get(k) is not None),pick.get('model_prob'))
        if original.get('prob_source') not in (None,'model'):raw=None
        # Exact archived selection's book only. A model-derived NB probability
        # or the Dabble payout sanity price never substitutes for sportsbook p.
        book=pick.get('market_nv')
        side='over' if row['side']=='more' else 'under'
        calibrated=fc.apply(fits[row['date']],dict(p=raw,m=book,side=side,league=row['league'])) if raw is not None else None
        box=boxes.get(row['event_id'],{}).get('players',{}).get(norm_name(row['player']))
        observed=(box or {}).get('min',(box or {}).get('toi'))
        prior=nba_expected(row['player'],{r['event_id'] for r in ledger if r['date']==row['date']},row['date']) if row['league']=='nba' else None
        expected=prior and prior['emin']
        cause=why=None
        if row['result']=='loss':
            cause='noise';why='Final explicit stat; one miss does not establish systematic bias.'
            if expected and observed is not None and ((side=='over' and observed<.85*expected) or (side=='under' and observed>1.15*expected)):
                cause='minutes/TOI';why=f'Observed {observed:.1f} versus prior-slate-only mean {expected:.1f}; association.'
            elif raw is not None and book is not None and raw-book>=.15:
                cause='market qualification';why=f'Model exceeds archived same-strike books by {100*(raw-book):.1f}pp.'
            elif book is not None and pick.get('close_fair') is not None and book-pick['close_fair']>=.05:
                cause='stale line';why='Archived same-side entry-to-close deterioration >=5pp; timing requires review.'
        rows.append(dict(row,model_prob=raw,probability_source='model' if raw is not None else None,
                         model_input='immutable delivery' if any(original.get(k) is not None for k in ('raw_model_p','model_prob','model_p','hit_prob')) else 'earliest exact pregame app capture' if raw is not None else None,
                         saved_delivered_probability=original.get('model_p'),calibrated_prob=calibrated,
                         calibration='Counterfactual fit on strictly earlier Pacific slates; not the displayed fitted probability',
                         book_prob=book,actual=number(row['actual']),line=number(row['line']),
                         minutes=observed,expected_minutes=expected,root_cause=cause,evidence=why,
                         real_bet=row['cohort']!='ungrouped_candidates',pnl=None))
    doc=dict(date='2026-11-12',placement_basis='Every delivered Dabble slip is real per Blaine. Candidate pools retain unknown ticket grouping; revisions/variants are graded separately.',
             n=len(rows),results=dict(Counter(r['result'] for r in rows)),miss_causes=dict(Counter(r['root_cause'] for r in rows if r['result']=='loss')),
             rows=rows,slips=summary['slips'],actual_pnl=None,
             pnl_reason='Actual per-ticket stakes and adjusted payout receipts absent; standard-table scenarios cannot establish realized-dollar P&L.')
    (OUT/'dabble_postmortem_2026-11-12.json').write_text(json.dumps(doc,indent=2)+'\n')
    pc=lambda x:'—' if x is None else f'{x:.1%}'
    lines=['# Dabble real-slip miss post-mortem — Nov 4','',doc['placement_basis'],'',doc['pnl_reason'],'',
           '| Slip | Player / side / line / stat | Model | Calibrated (prior nights) | Book | Actual | Cause | Evidence |',
           '|---|---|---:|---:|---:|---:|---|---|']
    for r in rows:
        if r['result']=='loss':lines.append(f"| {r['slip_id']} | {r['player']} {r['side']} {r['line']} {r['market']} | {pc(r['model_prob'])} | {pc(r['calibrated_prob'])} | {pc(r['book_prob'])} | {r['actual']} | {r['root_cause']} | {r['evidence']} |")
    (OUT/'dabble_postmortem_2026-11-12.md').write_text('\n'.join(lines)+'\n')
    unique={}
    for r in rows:
        if r['real_bet'] and r['period']=='full_game':unique.setdefault(contract_key(r),r)
    payouts=json.loads((ROOT/'data/dabble_payouts.json').read_text())
    normal=dict(date='2026-11-12',definition='Exact saved Dabble normal strike, both sides separate; no Kalshi alternate floors. All delivered full-ticket variants included; candidate pools excluded. Deduplicate repeated exposure.',
                real_deliveries=scorecard(list(unique.values()),break_even(payouts,16)),
                primary_delivered_only=summary['more_less_scorecard'],displayed_forecast_comparisons=summary['comparisons'])
    (OUT/'normal_more_less_2026-11-12.json').write_text(json.dumps(normal,indent=2)+'\n')
    lines=['# Normal-line More/Less by sport and stat','',normal['definition'],'',
           '| Sport | Stat | Side | N | W | L | Hit | Wilson 95% |','|---|---|---|---:|---:|---:|---:|---|']
    for r in normal['real_deliveries']:
        ci=r['wilson_95'];lines.append(f"| {r['league']} | {r['market']} | {r['side']} | {r['n']} | {r['wins']} | {r['losses']} | {pc(r['hit_rate'])} | {pc(ci[0])}–{pc(ci[1])} |")
    (OUT/'normal_more_less_2026-11-12.md').write_text('\n'.join(lines)+'\n')
    print('Dabble rows',len(rows),'misses',doc['miss_causes'],'unique delivered contracts',len(unique))


if __name__=='__main__':main()
