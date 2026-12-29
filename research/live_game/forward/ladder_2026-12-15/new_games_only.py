#!/usr/bin/env python3
"""Post-hoc descriptive split (NOT a new slice for promotion): grade only the NEW ladder games
(Dec 12-13 slates, not in the Dec 10 ladder grading) with the unchanged frozen clock_emp_v1 code path.
Reads forward/ladder_2026-12-15/cum_through_2026-12-13/ladder_rows_*.jsonl.gz. Writes new_games_only_metrics.json."""
import sys, json, gzip
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_forward_ladder_multi_v1 as ev
old = {json.loads(l)['event_id'] for l in gzip.open(HERE.parent / 'ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz', 'rt')}
out = {'note': 'descriptive split of the cumulative run; new = ladder games not in ladder_2026-12-10', 'old_games': sorted(old)}
for v in ('A_batch_aligned', 'B_att_le180'):
    rows = [json.loads(l) for l in gzip.open(HERE / 'cum_through_2026-12-13' / f'ladder_rows_{v}.jsonl.gz', 'rt')]
    new = [r for r in rows if r['event_id'] not in old]
    out[v] = {'new_games': sorted({r['event_id'] for r in new}), 'S2_both_sides': ev.sliceset(new)}
    for d in ('2026-12-12', '2026-12-13'):
        pass
(HERE / 'new_games_only_metrics.json').write_text(json.dumps(out, indent=1, default=str))
def f(s):
    if not s.get('rows'): return '0 rows'
    pr = s['paper_rule']; ci = lambda k: f"[{s[k][0]:+.4f},{s[k][1]:+.4f}]" if k in s else 'na'
    return (f"n={s['rows']} g={s['games']} hit={s['hit_rate_all']:.3f} mp={s['mean_model']:.3f} ask={s['mean_ask']:.3f} "
            f"dB={s['brier_model_minus_ask']:+.4f} {ci('brier_diff_ci90')} dLL={s['logloss_model_minus_ask']:+.4f} {ci('logloss_diff_ci90')} | rule picks={pr['picks']} "
            f"hit={pr.get('hit_rate')} PL={pr.get('pl_per_1_contract_before_fees')} {pr.get('pl_ci90')}")
for v in ('A_batch_aligned', 'B_att_le180'):
    print('=====', v, 'new games', len(out[v]['new_games']), out[v]['new_games'])
    for k, s in out[v]['S2_both_sides'].items(): print('  ', k, f(s))
