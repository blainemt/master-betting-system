"""Offline tests for the same-day overlap cap, effective_n_bets, pct_of_posted,
waived-posted band, and max_tickets_per_game logging.

Replays Dec 3 fills (jsonl + receipts, no network, no accept). Asserts that
VAa, VCa and WAa would have been refused by the 50% smaller-ticket cap
(they were under_target, so no cell-credit exception).
"""
import os, sys, ast
sys.path.insert(0, '/workspace/master-betting')
from research.risk.overlap import (
    overlap_frac_smaller, overlap_refusal, effective_n_bets, clusters_by_overlap,
    max_tickets_per_game, tickets_on_game, pct_of_posted, earns_cell_credit,
    waived_posted_check, default_posted_mult, is_quote_floor_waived,
    load_filled_same_day, flags,
)

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- unit ----
A = {('t1','yes'),('t2','yes'),('t3','yes'),('t4','yes')}
B = {('t1','yes'),('t2','yes'),('t5','yes')}  # 2 shared; min=3 -> 2/3
assert abs(overlap_frac_smaller(A, B) - 2/3) < 1e-12
ok, why, d = overlap_refusal(A, [dict(tag='B', legs=B)], thresh=0.5, earns_cell_credit=False)
assert not ok and d['shared']==2 and 'B' in why
ok, why, d = overlap_refusal(A, [dict(tag='B', legs=B)], thresh=0.5, earns_cell_credit=True)
assert ok and why is None  # cell credit exception
ok, _, _ = overlap_refusal(A, [dict(tag='C', legs={('t9','yes')})], thresh=0.5)
assert ok  # 0 overlap

# Jaccard is not the Risk method: 2/5=0.4 would be under 0.5, but smaller-share is 2/3
tickets = [dict(tag='A', legs=A), dict(tag='B', legs=B), dict(tag='D', legs={('z','yes')})]
assert effective_n_bets(tickets, 0.5) == 2

assert abs(pct_of_posted(549.81, 5014.67) - 549.81/5014.67) < 1e-12
assert pct_of_posted(519.25, 5089.14) < 0.15  # waived 1000x fills landed ~11% of posted
assert earns_cell_credit(549.81, 1000) is False
assert earns_cell_credit(778.85, 1000) is True
assert default_posted_mult(1000, waived=False) == 1600
assert default_posted_mult(1000, waived=True) == 1400
ok, why = waived_posted_check(5089.14, 1000, lowered=True)
assert not ok and '5089' in why
ok, why = waived_posted_check(1400, 1000, lowered=True)
assert ok
ok, why = waived_posted_check(5089.14, 1000, lowered=False)
assert ok  # cap only applies when the 40% floor is waived
assert is_quote_floor_waived({'MINPCT': '0.01'})
assert not is_quote_floor_waived({'MINPCT': '0.40'})

g_cand = [dict(ticker='KXNHLPTS-26DEC03WSHEDM-X', side='no', sport='nhl', game='WSHEDM'),
          dict(ticker='KXNHLPTS-26DEC03UTAVGK-X', side='no', sport='nhl', game='UTAVGK')]
g_fill = [dict(tag='F1', legs=[dict(ticker='KXNHLPTS-26DEC03WSHEDM-Y', side='yes', sport='nhl', game='WSHEDM')])]
mt = max_tickets_per_game(g_cand, g_fill)
assert mt['max_tickets_per_game'] == 2 and mt['tickets_per_game']['nhl:WSHEDM'] == 2
assert mt['tickets_per_game']['nhl:UTAVGK'] == 1  # candidate only

# place2 / build5 wiring (source-level, do not import place2 — it is a live script)
src = open(os.path.join(HERE, 'place2.py')).read()
ast.parse(src)
assert 'overlap_refusal' in src and 'sys.exit(14)' in src
assert '_effective_n_bets' in src and 'pct_of_posted' in src
assert 'max_tickets_per_game' in src
assert 'OVERLAP_THRESH' in src and 'OVERLAP_CAP_OK' in src
assert 'WAIVED_POSTED_OK' in src and 'sys.exit(15)' in src
# logging only: no per-game cap enforcement (Blaine: no per-game cap)
assert 'sys.exit' in src
assert 'max_tickets_per_game' in src and 'refusing accept' in src
# the per-game value is printed/written, not used as a refuse reason
assert 'GUARD overlap cap' in src
assert 'GUARD waived posted' in src
assert 'GUARD max_tickets_per_game' not in src
b5 = open(os.path.join(HERE, 'build5.py')).read()
ast.parse(b5)
assert 'default_posted_mult' in b5 and 'WAIVED_POSTED_OK' in b5

# ---- Dec 3 replay ----
filled = load_filled_same_day(
    slate_date='2026-12-03',
    placed_dir=HERE,
    sources=('jsonl', 'placed', 'receipts'),
)
# exact-date filter (loader keeps only 2026-12-03 when that date is not "also today" wait: today IS 2026-12-03)
filled = [t for t in filled if t.get('slate_date') in (None, '2026-12-03')]
# dedupe already done; require a tag
filled = [t for t in filled if t.get('tag')]
print('loaded %d Dec 3 filled tickets' % len(filled))

enb = effective_n_bets(filled, thresh=0.5)
print('today effective_n_bets=%d (30 tickets expected 15)' % enb)
assert len(filled) == 30, len(filled)
assert enb == 15, enb

refused = []
placed = []
for i, t in enumerate(filled):
    prior = placed  # tickets that would have been accepted under the cap
    credit = earns_cell_credit(t.get('filled_allin_mult'), t.get('target_multiple'))
    ok, why, det = overlap_refusal(t['legs'], prior, thresh=0.5, earns_cell_credit=credit)
    if not ok:
        refused.append(dict(tag=t['tag'], why=why, frac=det['frac'], vs=det['other_tag'],
                            shared=det['shared'], credit=credit, under=t.get('under_target'),
                            allin=t.get('filled_allin_mult'), target=t.get('target_multiple')))
    else:
        placed.append(t)

print('overlap cap would have refused %d tickets:' % len(refused))
for r in refused:
    print('  %s vs %s  %s  allin=%s target=%s under=%s credit=%s' % (
        r['tag'], r['vs'], r['why'], r['allin'], r['target'], r['under'], r['credit']))

must = {'VAa', 'VCa', 'WAa'}
got = {r['tag'] for r in refused}
assert must <= got, 'expected VAa/VCa/WAa refused, missing %s' % (must - got)

# JAa shares >50% with Bd but earns cell credit (36.01x on a 50x cell) — must pass
assert 'JAa' not in got
# PBa is the seed of the 1000x@75 cluster (19% with prior) — must pass
assert 'PBa' not in got

for g in ('WSHEDM', 'UTAVGK', 'BUFCGY'):
    on = tickets_on_game(filled, g)
    print('tickets on %s: %d  tags=%s' % (g, len(on), ','.join(t['tag'] for t in on)))
assert len(tickets_on_game(filled, 'WSHEDM')) == 27
assert len(tickets_on_game(filled, 'UTAVGK')) == 23
assert len(tickets_on_game(filled, 'BUFCGY')) == 23

# WAa place-time log values (candidate + already filled)
waa = next(t for t in filled if t['tag']=='WAa')
prior_w = [t for t in filled if t['ts_pt'] < waa['ts_pt']]
mt = max_tickets_per_game(
    # rebuild legs as game-bearing dicts from the ticket's game set
    [dict(sport=g.split(':')[0] if ':' in g else '', game=g.split(':')[-1], ticker='x', side='yes')
     for g in (waa.get('games') or [])],
    prior_w,
)
print('WAa max_tickets_per_game=%s game=%s (logging only, not a cap)' % (
    mt['max_tickets_per_game'], mt['max_tickets_per_game_game']))

print('ok')
