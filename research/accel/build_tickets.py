#!/usr/bin/env python3
"""GB-221: build per-ticket and per-leg tables from data/real_kalshi_combos.jsonl (read-only)."""
import json, re, collections
from pathlib import Path
ROOT = Path('/workspace/master-betting')
OUT = ROOT/'research/accel'
MONTHS = {m:i+1 for i,m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
DATE_RE = re.compile(r"-(2[567])(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")

def tdate(tk):
    m = DATE_RE.search(tk or '')
    return f"20{m.group(1)}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None

rows = [json.loads(l) for l in open(ROOT/'data/real_kalshi_combos.jsonl') if l.strip()]
for i, r in enumerate(rows): r['_i'] = i
lg = [r for r in rows if r.get('row_type') == 'leg_grades']
nl = [r for r in rows if r.get('row_type') != 'leg_grades']
def tk(r): return r.get('ticker') or r.get('market_ticker')

# latest grade per ticker: prefer graded_complete, then latest graded_at, then file order
best = {}
for r in lg:
    k = r['ticker']
    key = (bool(r.get('graded_complete')), str(r.get('graded_at') or ''), r['_i'])
    if k not in best or key > best[k][0]:
        best[k] = (key, r)

place = collections.defaultdict(list)
for r in nl: place[tk(r)].append(r)

def first(rs, keys):
    for r in rs:
        for k in keys:
            v = r.get(k)
            if v not in (None, ''):
                return v
    return None

def num(x):
    try:
        return float(x)
    except Exception:
        return None

tickets = []
for t, (_, g) in best.items():
    ps = place.get(t, [])
    placed = first(ps, ('placed_at', 'ts_pt', 'placed', 'logged_at_pt'))
    legs = g.get('legs') or []
    dates = collections.Counter(tdate(l.get('market_ticker')) for l in legs if tdate(l.get('market_ticker')))
    slate = first(ps, ('slate_date',)) or (dates.most_common(1)[0][0] if dates else None)
    if not placed and slate is None:
        continue
    # settlement rows
    res = collections.Counter()
    for r in ps:
        for k in ('ticket_result', 'result', 'market_result', 'realized_result'):
            if r.get(k) is not None: res[str(r.get(k)).lower()] += 1
        for k in ('won', 'ticket_won'):
            if r.get(k) is not None: res['won' if r.get(k) else 'lost'] += 1
    pnl_vals = [num(r.get('pnl')) for r in ps if num(r.get('pnl')) is not None]
    stake = first(ps, ('stake_allin', 'all_in', 'allin', 'stake', 'actual_allin_cost', 'cost_dollars'))
    payout = first(ps, ('payout', 'revenue', 'payout_dollars'))
    contracts = first(ps, ('contracts',))
    tag = first(ps, ('tag', 'ticket', 'ticket_id')) or g.get('tag')
    tickets.append(dict(ticker=t, placed_at=placed, slate=slate, tag=tag, n_legs=len(legs),
        n_hit=g.get('n_hit'), n_miss=g.get('n_miss'), n_void=g.get('n_void'), n_unfin=g.get('n_unfinalized'),
        complete=g.get('graded_complete'), ticket_result=g.get('ticket_result'), res_votes=dict(res),
        pnl_last=pnl_vals[-1] if pnl_vals else None, stake=num(stake), payout=num(payout), contracts=num(contracts),
        target=num(first(ps, ('target_multiple', 'target_mult'))),
        fill_mult=num(first(ps, ('fill_multiple', 'filled_mult', 'filled_allin_mult', 'multiplier', 'multiple'))),
        placer=first(ps, ('placer',)), owner=first(ps, ('owner',)),
        in_game=any(r.get('in_game_legs') or r.get('in_game') for r in ps),
        paper=any(r.get('paper') for r in ps),
        legs=legs))
json.dump(tickets, open(OUT/'tickets_raw.json', 'w'), default=str)
print(len(tickets))
