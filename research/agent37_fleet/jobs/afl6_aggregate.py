#!/usr/bin/env python3
"""AFL-6 aggregation: multiple-testing ledger, promotion bar, candidates. Research only."""
import json, math, csv, os
import numpy as np
from scipy import stats

ROOT = '/workspace/master-betting/research/agent37_fleet/outputs/afl6_ticket_structure_caps'
SH = ROOT + '/shards'
def L(s): return json.load(open(f'{SH}/{s:03d}/result.json'))

rows = []
def p_from_t(t, df):
    if t is None: return None
    return float(2 * stats.t.sf(abs(t), df=max(df, 1)))

def add(track, shard, family, hyp, effect, t_game=None, t_date=None, p_game=None, p_date=None,
        n=None, games=None, dates=None, eligible=True, reason='', shadow=False, level_effect=None, extra=None):
    if p_game is None and t_game is not None:
        p_game = p_from_t(t_game, (games or 2) - 1)
    if p_date is None and t_date is not None:
        p_date = p_from_t(t_date, (dates or 2) - 1)
    ps = [p for p in (p_game, p_date) if p is not None]
    p_cons = max(ps) if ps else None
    degen = any(t is not None and abs(t) > 20 for t in (t_game, t_date))
    rows.append(dict(track=track, shard=shard, family=family, hypothesis=hyp, effect=effect, level_effect=level_effect,
                     t_game=t_game, t_date=t_date, p_game=p_game, p_date=p_date, p_conservative=p_cons,
                     n=n, games=games, dates=dates, eligible_family=bool(eligible), ineligible_reason=reason,
                     shadow=bool(shadow), degenerate=bool(degen), **(extra or {})))

# ---------- Track 1: player caps ----------
r0 = L(0)
for mode, s in r0['modes'].items():
    add('T1', 0, 'player_cap_level_ev', f'real tickets | {mode} | EV after RFQ vs 0', s['ev_after_rfq'], s['ev_rfq_t_game'], s['ev_rfq_t_date'],
        s.get('ev_rfq_p_game'), s.get('ev_rfq_p_date'), s['tickets'], s['games_anchor'], s['dates'], level_effect=s['ev_after_rfq'],
        extra={'ev_ex_top_payout': s.get('ev_after_rfq_ex_top_payout'), 'top_payout_share': s.get('top_payout_share'), 'wins': s.get('wins')})
for mode, p in r0['paired_vs_uncapped'].items():
    e = p['ev_after_rfq']
    add('T1', 0, 'player_cap_paired_ev', f'real tickets | {mode} minus uncapped | EV after RFQ', e.get('delta'), e.get('t_game'), e.get('t_date'),
        e.get('p_game'), e.get('p_date'), e.get('n'), e.get('games'), e.get('dates'))
    w = p['win']
    add('T1', 0, 'player_cap_paired_win', f'real tickets | {mode} minus uncapped | win rate', w.get('delta'), w.get('t_game'), w.get('t_date'),
        w.get('p_game'), w.get('p_date'), w.get('n'), w.get('games'), w.get('dates'))

# ---------- Track 1: reuse caps ----------
for s, lab in [(1, 'ticket_drop|combo_order'), (2, 'ticket_drop|highask_order'), (3, 'leg_drop|combo_order'), (4, 'leg_drop|highask_order'), (5, 'player_cap_highest_ask_then_ticket_drop|combo_order')]:
    rr = L(s)
    for cap, v in rr['caps'].items():
        if v.get('tickets', 0) == 0: continue
        if cap == '999' and s != 1: 
            continue  # uncapped baseline repeated
        nm = 'uncapped' if cap == '999' else f'max {cap} tickets per leg'
        add('T1', s, 'reuse_cap_level_ev', f'reuse cap {lab} | {nm} | EV after RFQ vs 0', v['ev_after_rfq'], v['ev_rfq_t_game'], v['ev_rfq_t_date'],
            v.get('ev_rfq_p_game'), v.get('ev_rfq_p_date'), v['tickets'], v['games_anchor'], v['dates'], level_effect=v['ev_after_rfq'],
            extra={'ev_ex_top_payout': v.get('ev_after_rfq_ex_top_payout'), 'top_payout_share': v.get('top_payout_share')})
        add('T1', s, 'reuse_cap_slate_roi', f'reuse cap {lab} | {nm} | slate ROI after RFQ vs 0', v['slate_roi_mean'], None, v['slate_roi_t'],
            None, v.get('slate_roi_p'), v['tickets'], None, v['slates'], eligible=False, reason='slate-level portfolio diagnostic (date clusters only)')
r6 = L(6)
if 'oos' in r6:
    o = r6['oos']
    add('T1', 6, 'reuse_cap_walkforward', 'walk-forward selected reuse cap minus uncapped | slate ROI', o['delta'], None, o['t_date'], None, o['p_date'],
        None, None, o['dates'], eligible=False, reason='walk-forward selection chose uncapped on every date (delta identically 0)')

# ---------- Track 2 grid ----------
cells = []
for s in range(8, 17):
    cells += [dict(c, shard=s) for c in L(s)['cells']]
seen = {}
for c in cells:
    if c.get('tickets', 0) == 0: continue
    shadow = c['pool'] == 'ex_ncaab_hp80' and False
    sig = (c['K'], c['pool'], c['policy'], c['tickets'], round(c['win_rate'], 6), round(c['ev_after_rfq'], 6))
    dup = sig in seen
    if not dup: seen[sig] = c
    lab = f"K{c['K']} | {c['pool']} | {c['policy']} | g{c['max_per_game']} p{c['max_per_player']} t{c['max_per_team']}"
    elig = not dup
    reason = 'duplicate cell (cap combination produced identical tickets)' if dup else ''
    if c['dates'] < 5:
        elig, reason = False, 'fewer than 5 dates'
    add('T2', c['shard'], 'grid_level_ev', lab + ' | EV after RFQ vs 0', c['ev_after_rfq'], c['ev_rfq_t_game'], c['ev_rfq_t_date'],
        c.get('ev_rfq_p_game'), c.get('ev_rfq_p_date'), c['tickets'], c['games_anchor'], c['dates'], eligible=elig, reason=reason,
        level_effect=c['ev_after_rfq'], extra={'ev_ex_top_payout': c.get('ev_after_rfq_ex_top_payout'), 'top_payout_share': c.get('top_payout_share'),
                                              'boot_p05': c.get('boot_ev_rfq_p05'), 'boot_p95': c.get('boot_ev_rfq_p95'), 'wins': c.get('wins'),
                                              'breakeven_flat_fill_ratio': c.get('breakeven_flat_fill_ratio'), 'leg_edge_threshold_after_rfq': c.get('leg_edge_threshold_after_rfq')})
r17 = L(17)
for b, v in r17['by_legs'].items():
    if v.get('tickets', 0) == 0: continue
    add('T2', 17, 'actual_ticket_size_ev', f'actual real tickets legs {b} | EV after RFQ vs 0', v['ev_after_rfq'], v['ev_rfq_t_game'], v['ev_rfq_t_date'],
        v.get('ev_rfq_p_game'), v.get('ev_rfq_p_date'), v['tickets'], v['games_anchor'], v['dates'], eligible=v['tickets'] >= 30 and v['dates'] >= 5,
        reason='' if v['tickets'] >= 30 and v['dates'] >= 5 else 'fewer than 30 tickets or 5 dates', level_effect=v['ev_after_rfq'])

# ---------- Track 3 legs ----------
for s, scope in [(18, 'ALL'), (19, 'NBA'), (20, 'NFL'), (21, 'NHL'), (22, 'NCAAB'), (23, 'ALL_occurrence'), (25, 'ALL_known_timing')]:
    rr = L(s)
    shadow = scope == 'NCAAB'
    for rn, e in rr['rules'].items():
        if rn == 'baseline_all' or e.get('n', 0) == 0: continue
        if rn == 'excl_ask_lt_0.85' or rn == 'pregame_gate+excl_ask_0.80_0.85':
            dup = True
        else:
            dup = False
        elig = not dup and not shadow and scope != 'ALL_occurrence'
        reason = 'duplicate rule (universe is ask>=0.80)' if dup else ('NCAAB shadow-only' if shadow else ('occurrence-weighted diagnostic' if scope == 'ALL_occurrence' else ''))
        add('T3', s, 'leg_rule_delta_roi', f'{scope} | {rn} | kept minus all net ROI', e.get('delta_roi_kept_minus_all'), e.get('droi_t_game'), e.get('droi_t_date'),
            e.get('droi_p_game'), e.get('droi_p_date'), e['n'], e['games'], e['dates'], eligible=elig, reason=reason, shadow=shadow, level_effect=e.get('roi_net'),
            extra={'kept_roi_net': e.get('roi_net'), 'kept_roi_t_game': e.get('roi_t_game'), 'kept_roi_t_date': e.get('roi_t_date'), 'bust_rate': e.get('bust_rate')})
        add('T3', s, 'leg_rule_level_roi', f'{scope} | {rn} | kept legs net ROI vs 0', e.get('roi_net'), e.get('roi_t_game'), e.get('roi_t_date'),
            e.get('roi_p_game'), e.get('roi_p_date'), e['n'], e['games'], e['dates'], eligible=elig, reason=reason, shadow=shadow, level_effect=e.get('roi_net'))
    ig = rr['in_game_flag']['in_game']
    if ig.get('n', 0):
        add('T3', s, 'in_game_diagnostic', f'{scope} | in-game placed legs | hit minus ask', ig['hit_minus_ask'], ig['gap_t_game'], ig['gap_t_date'],
            ig['gap_p_game'], ig['gap_p_date'], ig['n'], ig['games'], ig['dates'], eligible=False, reason='diagnostic of placement timing (covered by pregame_gate rule)', shadow=shadow)

r24 = L(24)
for rn, v in r24['rules'].items():
    if v.get('tickets', 0) == 0: continue
    add('T3', 24, 'ticket_rule_level_ev', f'real tickets | {rn} | EV after RFQ vs 0', v['ev_after_rfq'], v['ev_rfq_t_game'], v['ev_rfq_t_date'],
        v.get('ev_rfq_p_game'), v.get('ev_rfq_p_date'), v['tickets'], v['games_anchor'], v['dates'], eligible=rn != 'baseline_all_tickets', reason='' if rn != 'baseline_all_tickets' else 'baseline',
        level_effect=v['ev_after_rfq'], extra={'ev_ex_top_payout': v.get('ev_after_rfq_ex_top_payout'), 'top_payout_share': v.get('top_payout_share')})
for rn, p in r24['paired_vs_baseline'].items():
    e = p['ev_after_rfq']
    add('T3', 24, 'ticket_rule_paired_ev', f'real tickets | {rn} minus baseline | EV after RFQ', e.get('delta'), e.get('t_game'), e.get('t_date'),
        e.get('p_game'), e.get('p_date'), e.get('n'), e.get('games'), e.get('dates'),
        eligible=not e.get('degenerate'), reason='degenerate: every affected ticket still lost, delta identically 0' if e.get('degenerate') else '',
        level_effect=r24['rules'][rn].get('ev_after_rfq'))

# ---------- Track 4 ----------
S = {}
for s in range(26, 36):
    for n, v in L(s)['strategies'].items():
        S[n] = (s, v)
for n, (s, v) in sorted(S.items()):
    if v.get('days', 0) == 0: continue
    add('T4', s, 'portfolio_daily_ev', f'{n} | daily $1 return after costs vs 0', v['ev_per_dollar'], None, v['ev_t_date'], None, v['ev_p_date'],
        v['days'], None, v['days'], level_effect=v['ev_per_dollar'], extra={'compound_ending_bankroll': v['compound_ending_bankroll_from_1'], 'hit_rate': v['hit_rate']})

# ---------- BH + Bonferroni over eligible ----------
elig = [r for r in rows if r['eligible_family'] and r['p_conservative'] is not None]
m = len(elig)
ps = sorted([(r['p_conservative'], i) for i, r in enumerate(elig)])
q = [None] * m
prev = 1.0
for rank in range(m, 0, -1):
    p, i = ps[rank - 1]
    val = min(prev, p * m / rank)
    q[i] = val; prev = val
for i, r in enumerate(elig):
    r['bh_q'] = q[i]
    r['bonf_p'] = min(1.0, r['p_conservative'] * m)
for r in rows:
    r.setdefault('bh_q', None); r.setdefault('bonf_p', None)
    ts = [t for t in (r['t_game'], r['t_date']) if t is not None]
    both = (r['t_game'] is not None and r['t_date'] is not None)
    r['t_ge_3_both'] = bool(both and r['t_game'] >= 3.0 and r['t_date'] >= 3.0) or bool((not both) and len(ts) == 1 and ts[0] >= 3.0 and r['t_game'] is None)
    size_ok = (r['games'] is None or r['games'] >= 30) and (r['dates'] is not None and r['dates'] >= 5)
    lvl = r['level_effect'] if r['level_effect'] is not None else r['effect']
    r['positive_level'] = bool(lvl is not None and lvl > 0)
    frag = r.get('top_payout_share')
    r['outlier_fragile'] = bool(frag is not None and frag > 0.5) or bool(r.get('ev_ex_top_payout') is not None and r['effect'] is not None and r['effect'] > 0 and r['ev_ex_top_payout'] <= 0)
    r['stat_clear'] = bool(r['eligible_family'] and r['t_ge_3_both'] and r['bh_q'] is not None and r['bh_q'] <= 0.05 and r['bonf_p'] <= 0.05 and size_ok and not r['degenerate'] and not r['shadow'])
    r['promoted'] = bool(r['stat_clear'] and r['positive_level'] and not r['outlier_fragile'])

fields = ['track', 'shard', 'family', 'hypothesis', 'effect', 'level_effect', 't_game', 't_date', 'p_game', 'p_date', 'p_conservative', 'bh_q', 'bonf_p',
          'n', 'games', 'dates', 'eligible_family', 'ineligible_reason', 'shadow', 'degenerate', 't_ge_3_both', 'positive_level', 'outlier_fragile', 'stat_clear', 'promoted',
          'ev_ex_top_payout', 'top_payout_share', 'wins', 'boot_p05', 'boot_p95', 'breakeven_flat_fill_ratio', 'leg_edge_threshold_after_rfq', 'kept_roi_net', 'kept_roi_t_game', 'kept_roi_t_date', 'bust_rate', 'compound_ending_bankroll', 'hit_rate']
with open(ROOT + '/multiple_testing_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader()
    for r in rows: w.writerow(r)
with open(ROOT + '/multiple_testing_ledger.jsonl', 'w') as f:
    for r in rows: f.write(json.dumps(r, default=str) + '\n')

summ = {'ledger_rows': len(rows), 'eligible_hypotheses': m,
        'eligible_t_ge_3_positive_direction': sum(1 for r in elig if r['t_ge_3_both']),
        'eligible_bh_pass': sum(1 for r in elig if r['bh_q'] is not None and r['bh_q'] <= 0.05),
        'eligible_bonf_pass': sum(1 for r in elig if r['bonf_p'] is not None and r['bonf_p'] <= 0.05),
        'stat_clear': sum(1 for r in rows if r['stat_clear']), 'promoted': sum(1 for r in rows if r['promoted'])}
print(json.dumps(summ, indent=1))
print('--- stat clears')
for r in rows:
    if r['stat_clear']:
        print(r['track'], r['family'], r['hypothesis'], 'eff', r['effect'], 'lvl', r['level_effect'], 'tg', r['t_game'], 'td', r['t_date'], 'q', r['bh_q'], 'bonf', r['bonf_p'], 'pos', r['positive_level'], 'frag', r['outlier_fragile'], 'prom', r['promoted'])
print('--- eligible positive-direction t>=3 on both (any)')
for r in elig:
    if r['t_ge_3_both']:
        print(r['track'], r['family'], r['hypothesis'], 'eff', round(r['effect'], 4) if r['effect'] is not None else None, 'lvl', r['level_effect'], 'tg', r['t_game'], 'td', r['t_date'], 'q', round(r['bh_q'], 4), 'bonf', round(r['bonf_p'], 4))
json.dump(summ, open('/tmp/afl6_ledger_summary.json', 'w'))
