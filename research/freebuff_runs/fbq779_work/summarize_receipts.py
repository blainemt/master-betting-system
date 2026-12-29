#!/usr/bin/env python3
"""FBQ-779 receipts summary: leg_grades + fill rows + real_bets files."""
import json, glob, collections, re, os

ROOT = '/workspace/master-betting'

def load_jsonl(p):
    rows = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

MON = {m: i+1 for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}

def iso_from_ticker(tk):
    m = re.search(r'-(\d{2})([A-Z]{3})(\d{2})', str(tk))
    if not m:
        return None
    yy, mon, dd = m.group(1), m.group(2), m.group(3)
    if mon not in MON:
        return None
    return f"20{yy}-{MON[mon]:02d}-{int(dd):02d}"

rows = load_jsonl(ROOT + '/data/real_kalshi_combos.jsonl')
lg = [r for r in rows if r.get('row_type') == 'leg_grades']
fills = [r for r in rows if isinstance(r.get('legs'), list) and r.get('legs') and r.get('event') in
         ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed')]

print('leg_grades:', len(lg), 'unique ticker:', len(set(r.get('ticker') for r in lg)))
print('lg unique order_id:', len(set(r.get('order_id') for r in lg if r.get('order_id'))))
print('lg ref_id unique:', len(set(r.get('ref_id') for r in lg)))
tk_counts = collections.Counter(r.get('ticker') for r in lg)
print('lg ticker multiplicity:', collections.Counter(tk_counts.values()).most_common())
print('lg ticket_result:', collections.Counter(r.get('ticket_result') for r in lg))
print('lg graded_complete:', collections.Counter(r.get('graded_complete') for r in lg))
print('lg ticket_type:', collections.Counter(r.get('ticket_type') for r in lg))
# pnl/stake availability
print('lg with pnl:', sum(1 for r in lg if r.get('pnl') is not None), 'stake:', sum(1 for r in lg if r.get('stake') is not None))
# dates from legs
date_counts = collections.Counter()
multi = 0
for r in lg:
    ds = set()
    for l in r.get('legs') or []:
        iso = iso_from_ticker(l.get('market_ticker') or l.get('ticker'))
        if iso:
            ds.add(iso)
    if len(ds) == 1:
        date_counts[next(iter(ds))] += 1
    elif len(ds) > 1:
        multi += 1
        # assign max date as slate (evening games cross ET midnight rarely)
        date_counts[sorted(ds)[-1]] += 1
    else:
        date_counts['NONE'] += 1
print('lg multi-date tickets:', multi)
print('lg distinct dates:', len([d for d in date_counts if d != 'NONE']))
print('lg dates:', sorted(date_counts.items()))
# duplicate ticker check: are duplicates same legs/result?
bytk = collections.defaultdict(list)
for r in lg:
    bytk[r.get('ticker')].append(r)
diffs = 0
for tk, rs in bytk.items():
    if len(rs) > 1:
        legsets = {tuple(sorted((l.get('market_ticker'), l.get('side')) for l in (r.get('legs') or []))) for r in rs}
        res = {r.get('ticket_result') for r in rs}
        if len(legsets) > 1 or len(res) > 1:
            diffs += 1
print('lg duplicate tickers with differing legs/result:', diffs)

# fills
print('\nfills:', len(fills), 'unique ticker:', len(set(r.get('ticker') or r.get('market_ticker') for r in fills)))
print('fills unique order_id:', len(set(r.get('order_id') for r in fills if r.get('order_id'))))
print('fills with slate_date:', sum(1 for r in fills if r.get('slate_date')))
fill_dates = collections.Counter(r.get('slate_date') for r in fills if r.get('slate_date'))
print('fills dates:', sorted(fill_dates.items()))
print('fills with order_id:', sum(1 for r in fills if r.get('order_id')))
print('fills with stake/cost/all_in:', sum(1 for r in fills if any(r.get(k) is not None for k in ('stake','cost','all_in','allin'))))
# match fills to leg_grades by ticker and order_id
lg_tickers = set(r.get('ticker') for r in lg)
lg_oids = set(r.get('order_id') for r in lg if r.get('order_id'))
m_tk = sum(1 for r in fills if (r.get('ticker') or r.get('market_ticker')) in lg_tickers)
m_oid = sum(1 for r in fills if r.get('order_id') in lg_oids)
print('fills matched to lg by ticker:', m_tk, 'by order_id:', m_oid)

# all tickets union by ticker
# real_bets ticket files
fs = sorted(glob.glob(ROOT + '/data/real_bets/*.json'))
rb_tickets = []
for p in fs:
    try:
        d = json.load(open(p))
    except Exception:
        continue
    if isinstance(d, dict) and isinstance(d.get('legs'), list) and d.get('legs'):
        rb_tickets.append((p, d))
print('\nreal_bets dict files with legs:', len(rb_tickets))
rb_dates = collections.Counter(d.get('slate_date') for p, d in rb_tickets if d.get('slate_date'))
print('rb dates:', sorted(rb_dates.items()))
rb_events = collections.Counter(d.get('event') for p, d in rb_tickets)
print('rb events:', rb_events.most_common())
rb_placed = collections.Counter(d.get('placed') for p, d in rb_tickets)
print('rb placed:', rb_placed.most_common())
rb_tickers = set(d.get('ticker') or d.get('market_ticker') for p, d in rb_tickets)
rb_oids = set(d.get('order_id') for p, d in rb_tickets if d.get('order_id'))
print('rb unique tickers:', len(rb_tickers), 'unique oids:', len(rb_oids))
print('rb tickers intersect lg:', len(rb_tickers & lg_tickers), 'oids intersect lg:', len(rb_oids & lg_oids))
print('rb tickers intersect fill:', len(rb_tickers & set(r.get('ticker') or r.get('market_ticker') for r in fills)))
# Dec 26 files
dec26 = [(os.path.basename(p), d.get('ticket') or d.get('tag'), len(d.get('legs', [])), d.get('placed'), d.get('stake'), d.get('ticker')) for p, d in rb_tickets if d.get('slate_date') == '2026-12-26']
print('\nDec26 rb files count:', len(dec26))
for x in dec26[:50]:
    print(x)
