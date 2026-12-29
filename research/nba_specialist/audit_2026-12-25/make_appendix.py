#!/usr/bin/env python3
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
V = json.load(open(HERE + '/audit_legs_verdicts.json'))
f = lambda x: '—' if x is None else f'{x:.2f}'
lines = ['| Game | Leg | Source | Ask | Raw | Cal (logger) | Cal (pool 11:55) | Cal (fill) | Hist miss (n) | Flags | Verdict | Swap to / reason |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|']
order = {'DROP': 0, 'SWAP': 1, 'KEEP': 2, 'N/A (tipped)': 3}
for r in sorted(V, key=lambda r: (order[r['verdict']], r['game_n'], r['player'], r['leg'])):
    src = []
    if r['in_pool_1155']: src.append('pool' + (f" {r['pool_tier']}" if r['pool_tier'] else ''))
    if r['filled_tickets']: src.append('filled ' + r['filled_tickets'])
    flags = ''.join(c for c, k in [('L', 'now_flag_drop_lowalt_yes_miss15'), ('B', 'now_model_below_ask'), ('T', 'now_flag_trap_miss_gt15'), ('Q', 'now_has_qdtd_teammate')] if r.get(k))
    hist = f"{r['now_hist_miss_rate']:.0%} ({r['now_hist_n']})" if r.get('now_hist_miss_rate') is not None else '—'
    tail = (f"→ {r['swap_to']}; " if r['swap_to'] else '') + r['reasons']
    lines.append(f"| {r['game_n']} | {r['leg']} | {'; '.join(src)} | {f(r['ask_used'])} | {f(r.get('now_raw_model_p'))} | {f(r.get('now_cal_p'))} | {f(r.get('pool_cal_1015'))} | {f(r.get('filled_cal_at_placement'))} | {hist} | {flags or '—'} | **{r['verdict']}** | {tail.replace('|', '/')} |")
open(HERE + '/appendix_legs.md', 'w').write('\n'.join(lines) + '\n')
print(len(lines) - 2)
