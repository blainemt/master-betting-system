#!/usr/bin/env python3
"""Inspect receipts fields: leg_grades, settlement, fills, rb tickets."""
import json, glob, collections, re, os

ROOT = '/workspace/master-betting'
def load_jsonl(p):
    rows=[]
    with open(p) as f:
        for line in f:
            line=line.strip()
            if line: rows.append(json.loads(line))
    return rows

rows = load_jsonl(ROOT + '/data/real_kalshi_combos.jsonl')
lg = [r for r in rows if r.get('row_type')=='leg_grades']
print('n lg', len(lg))
# sample full record excluding legs
r = lg[-1]
print('LG sample (no legs):', json.dumps({k:v for k,v in r.items() if k!='legs'})[:1200])
print('legs len', len(r.get('legs',[])), 'leg0:', json.dumps(r['legs'][0])[:500])

# check value counts of stake/pnl/ticket_result etc
for k in ['stake','pnl','won','ticket_result','graded_complete','is_correction','source','ticket_type']:
    vals=[x.get(k) for x in lg]
    nonnull=sum(1 for v in vals if v is not None)
    print(k, 'nonnull', nonnull, 'sample', collections.Counter(str(v) for v in vals).most_common(4))

# settlement records
sett=[r for r in rows if r.get('event')=='settlement']
print('\nsettlement', len(sett), 'sample:', json.dumps(sett[-1])[:400])
print('settlement keys union:', sorted({k for r in sett for k in r}))
ml=[r for r in rows if r.get('event')=='missed_legs_final_regrade']
print('\nmissed_regrade', len(ml), 'with pnl', sum(1 for r in ml if r.get('pnl') is not None), 'sample:', json.dumps({k:v for k,v in ml[-1].items() if k not in ('missed_legs_final','voided_legs')})[:500])

# fills stake fields
fills=[r for r in rows if r.get('event') in ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed') and isinstance(r.get('legs'),list) and r.get('legs')]
print('\nfills sample keys:', sorted(fills[-1].keys()))
print('fill sample:', json.dumps({k:v for k,v in fills[-1].items() if k!='legs'})[:1000])
for k in ['stake','all_in','allin','cost','contracts','payout','yes_price','fill_multiple','posted_mult','cal_joint']:
    print(' fill', k, sum(1 for r in fills if r.get(k) is not None))

# rb tickets: event None vs combo_fill
fs=sorted(glob.glob(ROOT+'/data/real_bets/*.json'))
rb=[(p,json.load(open(p))) for p in fs]
rbt=[(p,d) for p,d in rb if isinstance(d,dict) and isinstance(d.get('legs'),list) and d.get('legs')]
print('\nrb tickets', len(rbt))
for ev in sorted({str(d.get('event')) for p,d in rbt}):
    sub=[(p,d) for p,d in rbt if str(d.get('event'))==ev]
    print('EVENT', ev, 'n', len(sub), 'dates', sorted({d.get('slate_date') for p,d in sub})[:8], '...')
    p,d=sub[-1]
    print('  keys', sorted(d.keys())[:40])
    print('  sample', json.dumps({k:v for k,v in d.items() if k not in ('legs','fills','order','quotes','rfq','preflight')})[:900])
# Dec 26 files details
print('\n--- Dec 26 rb tickets ---')
for p,d in rbt:
    if d.get('slate_date')=='2026-12-26':
        print(os.path.basename(p), '| ticket=',d.get('ticket') or d.get('ticket_id') or d.get('tag'), '| ev=',d.get('event'), '| placed=',d.get('placed'), '| nlegs=',len(d.get('legs',[])), '| stake=',d.get('stake'), '| all_in=',d.get('all_in') or d.get('allin'), '| ticker=',d.get('ticker'))
