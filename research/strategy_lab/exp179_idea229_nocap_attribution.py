"""Exp 179 addendum 2: SA (O1) with no share cap vs cap 0.5, same machinery as exp179_idea229_cap_sa.py (its definitions are exec-ed up to the per-night loop). POST-HOC descriptive."""
import json, numpy as np
SD = '/workspace/master-betting/research/strategy_lab'
src = open(f'{SD}/exp179_idea229_cap_sa.py').read(); ns = {'__name__': 'e179defs'}
exec(compile(src[:src.index("for night in ('2026-12-02', '2026-12-03'):")], 'e179defs', 'exec'), ns)
out = {}
for night in ('2026-12-02', '2026-12-03'):
    d = ns['prep'](night); hits = {'cal_cap': ns['hits_mat'](d, ns['CAP'], ns['RHO'], True, ns['NSIM_EVAL'], [179, 1, int(night[-2:])]), 'ask': ns['hits_mat'](d, ns['ASK'], ns['RHO'], True, ns['NSIM_EVAL'], [179, 1, int(night[-2:])])}
    train = ns['hits_mat'](d, ns['CAP'], ns['RHO'], True, ns['NTRAIN'], [179, 3, int(night[-2:])]); act = ns['metrics'](d, d['act'], hits); nr = dict(actual=act)
    for name, capN in (('no_cap', d['N']), ('cap_0.5', int(.5 * d['N'] + 1e-9))):
        rng = np.random.default_rng([179, 7, int(night[-2:]), capN]); init = None; att = 0
        while init is None and att < 2000: att += 1; init = ns['greedy'](d, capN, rng)
        runs = [ns['sa'](d, capN, 'O1', train, init, [179, 8, int(night[-2:]), capN, rs]) for rs in range(ns['NREST'])]; bt, bs, cs, acc = max(runs, key=lambda r: r[1]); mm = ns['metrics'](d, bt, hits)
        for m in ('cal_cap', 'ask'): mm[f'{m}_P_ratio'] = round(mm[m]['P_ge1'] / act[m]['P_ge1'], 4); mm[f'{m}_payout_ratio'] = round(mm[m]['exp_payout'] / act[m]['exp_payout'], 4)
        nr[name] = mm
    out[night] = nr
json.dump(out, open(f'{SD}/exp179_idea229_nocap_attribution_results.json', 'w'), indent=1)
for n, nr in out.items():
    for k in ('no_cap', 'cap_0.5'): print(n, k, {x: nr[k][x] for x in ('cal_cap_P_ratio', 'cal_cap_payout_ratio', 'ask_P_ratio', 'ask_payout_ratio', 'max_shared_leg_fraction', 'effective_n_bets', 'legs_per_ticket_mean')})
