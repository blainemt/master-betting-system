#!/usr/bin/env python3
"""FBQ-779 exploration: summarize ticket receipts and coverage (read-only)."""
import json, glob, collections, os, re, sys

ROOT = '/workspace/master-betting'
COMBOS = ROOT + '/data/real_kalshi_combos.jsonl'
BETS = ROOT + '/data/real_bets'


def load_jsonl(p):
    rows = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


rows = load_jsonl(COMBOS)
print('combos jsonl rows:', len(rows))

# 1) legs rows with legs list
with_legs = [r for r in rows if isinstance(r.get('legs'), list) and r.get('legs')]
print('rows with nonempty legs:', len(with_legs))
print('  event breakdown:', collections.Counter(r.get('event') for r in with_legs).most_common(15))
print('  row_type breakdown:', collections.Counter(r.get('row_type') for r in with_legs).most_common(10))
print('  has slate_date:', sum(1 for r in with_legs if r.get('slate_date')))
print('  has order_id:', sum(1 for r in with_legs if r.get('order_id')))
print('  has stake:', sum(1 for r in with_legs if r.get('stake') is not None))
print('  has pnl:', sum(1 for r in with_legs if r.get('pnl') is not None))
print('  has ticket_result:', sum(1 for r in with_legs if r.get('ticket_result') is not None))
print('  has result:', sum(1 for r in with_legs if r.get('result') is not None))
print('  has won:', sum(1 for r in with_legs if r.get('won') is not None))

# 2) leg_grades rows
lg = [r for r in rows if r.get('row_type') == 'leg_grades']
print('\nleg_grades rows:', len(lg))
print('  slate_date present:', sum(1 for r in lg if r.get('slate_date')))
print('  graded_complete true:', sum(1 for r in lg if r.get('graded_complete')))
print('  is_correction true:', sum(1 for r in lg if r.get('is_correction')))
print('  ticket_result values:', collections.Counter(r.get('ticket_result') for r in lg).most_common())
if lg:
    print('  leg_grades keys:', sorted(lg[0].keys()))
    l0 = lg[0]['legs'][0]
    print('  leg0 keys:', sorted(l0.keys()))
    print('  leg0 sample:', json.dumps(l0)[:600])

# date coverage from leg ticker patterns e.g. KXNBAPTS-26DEC26...
def parse_date_from_tickers(legs):
    dates = set()
    for l in legs:
        tk = l.get('market_ticker') or l.get('ticker') or ''
        m = re.search(r'-(\d{2}[A-Z]{3}\d{2})', tk)
        if m:
            dates.add(m.group(1))
    return sorted(dates)


lg_dates = collections.Counter()
lg_ndates = collections.Counter()
for r in lg:
    ds = parse_date_from_tickers(r.get('legs') or [])
    for d in ds:
        lg_dates[d] += 1
    lg_ndates[len(ds)] += 1
print('  leg_grades ticker-date count:', len(lg_dates), 'range', min(lg_dates) if lg_dates else None, max(lg_dates) if lg_dates else None)
print('  n distinct dates per ticket:', lg_ndates.most_common(5))
print('  top dates:', lg_dates.most_common(15))

# 3) combo_fill/accept_fill rows with legs + slate_date
fills = [r for r in rows if r.get('event') in ('combo_fill', 'accept_fill', 'accept_fill_reconstructed', 'combo_placed') and isinstance(r.get('legs'), list) and r.get('legs')]
print('\nfill-ish rows with legs:', len(fills))
print('  slate_date present:', sum(1 for r in fills if r.get('slate_date')))
fd = collections.Counter(r.get('slate_date') for r in fills if r.get('slate_date'))
print('  fill dates:', sorted(fd.items()))
print('  fill tags sample:', collections.Counter(r.get('tag') for r in fills).most_common(10))

# 4) data/real_bets files
fs = sorted(glob.glob(BETS + '/*.json'))
print('\nreal_bets files:', len(fs))
kinds = collections.Counter()
dates = collections.Counter()
ticket_files = []
legs_files = []
err = 0
for p in fs:
    try:
        d = json.load(open(p))
    except Exception:
        err += 1
        continue
    if isinstance(d, dict):
        kinds['dict:' + str(d.get('event'))] += 1
        if d.get('slate_date'):
            dates[d['slate_date']] += 1
        ticket_files.append((p, d))
    elif isinstance(d, list):
        kinds['list'] += 1
        legs_files.append((p, d))
print('  kind counts:', kinds.most_common(20), 'err', err)
print('  ticket file dates:', sorted(dates.items()))
print('  n ticket-like dicts:', len(ticket_files), 'n list files:', len(legs_files))

# keys of ticket dict files and whether they have result/pnl/order
tkeys = collections.Counter()
for p, d in ticket_files:
    for k in d:
        tkeys[k] += 1
print('  top ticket keys:', tkeys.most_common(40))
# check any placed/filled fields
print('  ticket dicts with order_id:', sum(1 for p, d in ticket_files if d.get('order_id')))
print('  ticket dicts with legs:', sum(1 for p, d in ticket_files if isinstance(d.get('legs'), list) and d.get('legs')))
print('  ticket dicts with placed is True:', sum(1 for p, d in ticket_files if d.get('placed') is True))
print('  ticket dicts with fill:', sum(1 for p, d in ticket_files if d.get('fill_multiple') is not None or d.get('fills') is not None))
print('  ticket dicts with result/pnl/won:', sum(1 for p, d in ticket_files if any(d.get(k) is not None for k in ('result', 'pnl', 'won', 'ticket_result'))))

# sample one ticket file key values
if ticket_files:
    p, d = ticket_files[-1]
    print('  sample file:', os.path.basename(p), 'keys:', list(d.keys())[:30])
    print('  sample slate_date:', d.get('slate_date'), 'placed:', d.get('placed'), 'stake:', d.get('stake'), 'all_in:', d.get('all_in'), 'order_id:', d.get('order_id'))
    print('  sample legs0:', json.dumps((d.get('legs') or [{}])[0])[:400])
