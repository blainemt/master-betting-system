"""Exp 176 part 0: recompute Ideas' 8-ticket check set (GFa GAa GCa HAa IBa QNa QPa QVa) on exactly that tag set. Reuses Exp 174 ticket builder."""
import json
src = open('/workspace/master-betting/research/strategy_lab/exp174_ladder_runway_nested.py').read().split("out = dict(prereg_sha256")[0].replace('exp174_leg_results', 'exp176_leg_results')
exec(src)
def status(x):
    st = [WON[t] for t, _ in x['legs']]
    return 'dead' if any(w == 0 for w in st) else 'won' if all(w == 1 for w in st) else 'pending'
TAGS = ['GFa', 'GAa', 'GCa', 'HAa', 'IBa', 'QNa', 'QPa', 'QVa']
S = [x for x in TM if x['tag'] in TAGS and x['night'] == '2026-12-03']
rows = [dict(tag=x['tag'], n_legs=x['n'], posted=x['P'], status=status(x), stake=x['s'], p_cal=round(x['p_cal'], 5), p_cap=round(x['p_cap'], 5), p_ask_v2=round(x['p_ask'], 5), p_ask_receipt=x['p_ask_receipt'], high=x['high'], label=x['label']) for x in sorted(S, key=lambda x: TAGS.index(x['tag']))]
out = dict(found=len(S), rows=rows, sum_cal=round(sum(r['p_cal'] for r in rows), 4), sum_cal_cap=round(sum(r['p_cap'] for r in rows), 4), sum_ask_v2=round(sum(r['p_ask_v2'] for r in rows), 4),
           sum_ask_receipt=round(sum(r['p_ask_receipt'] or 0 for r in rows), 4), stake=round(sum(r['stake'] for r in rows), 2), claim=dict(cal=0.0217, ask=0.0451, stake=8.35))
# leave-one-out: which 7-subsets or swaps? just report each ticket's contribution
out['status_counts'] = {s: sum(r['status'] == s for r in rows) for s in ('dead', 'won', 'pending')}
json.dump(out, open('/workspace/master-betting/research/strategy_lab/exp176_check_set_results.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
