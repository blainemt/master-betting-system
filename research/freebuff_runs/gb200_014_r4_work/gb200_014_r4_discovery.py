"""GB200-014 refill4 discovery: score 19 NEW NHL variants on discovery only,
apply BH/Bonferroni (new family + global cumulative), write frozen rules."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gb200_014_r4_rules import (BASE, FOLD_CUTS_KALSHI, FOLD_CUTS_REAL, VARIANTS,
                                bh_flags, cell_stats, collect_prior_p_and_rules,
                                folds_of, load_disc, load_kalshi)

disc = load_disc()
kal = load_kalshi()
prior_p, prior_rules = collect_prior_p_and_rules()

results = []
pvals = []
for vid, rule, pred, src in VARIANTS:
    assert rule not in prior_rules, f"rule repeats prior lane rule: {rule}"
    if src == 'real':
        sub = disc[pred(disc)]
        st = cell_stats(sub, 'hit', 'price', 'game_key')
        fo = folds_of(sub, 'placed_date', FOLD_CUTS_REAL, 'hit', 'price', 'game_key')
    else:
        sub = kal[pred(kal)]
        st = cell_stats(sub, 'outcome_hit', 'ask', 'game')
        fo = folds_of(sub, 'date', FOLD_CUTS_KALSHI, 'outcome_hit', 'ask', 'game')
    results.append({"id": vid, "rule": rule, "source": src,
                    "discovery": st, "folds": fo})
    pvals.append(st['p'])

flags, m_new = bh_flags(pvals, q=0.10)
bonf_new = 0.05 / m_new if m_new else None
# global cumulative family: prior p's + new p's; rank = count of combined p <= this p
all_p = prior_p + [p for p in pvals if p is not None]
combined = sorted(all_p)
glob_pass = {}
for i, p in enumerate(pvals):
    if p is None:
        glob_pass[i] = False
    else:
        rank = sum(1 for q in combined if q <= p)
        glob_pass[i] = bool(p <= (rank / len(combined)) * 0.10)

ledger = []
for i, r in enumerate(results):
    r['bh_new_q10'] = bool(flags[i])
    r['bonf_new'] = bool(pvals[i] is not None and bonf_new is not None and pvals[i] <= bonf_new)
    r['bh_global_q10'] = bool(glob_pass[i])
    ledger.append({"id": r['id'], "rule": r['rule'], "source": r['source'],
                   "n": r['discovery']['n'], "games": r['discovery']['games'],
                   "edge_pp": (None if r['discovery']['edge'] is None
                               else round(r['discovery']['edge'] * 100, 2)),
                   "p": r['discovery']['p'],
                   "bh_new_q10": r['bh_new_q10'], "bonf_new": r['bonf_new'],
                   "bh_global_q10": r['bh_global_q10'],
                   "fold_valid": r['folds']['valid'], "fold_stable": r['folds']['stable']})

with open(BASE / 'multiple_testing_ledger_r4.jsonl', 'w') as f:
    for row in ledger:
        f.write(json.dumps(row) + '\n')

frozen = [{"id": r['id'], "rule": r['rule'], "source": r['source'],
           "fold_stable": r['folds']['stable'], "fold_valid": r['folds']['valid'],
           "disc_edge": r['discovery']['edge'], "disc_p": r['discovery']['p'],
           "bh_new": r['bh_new_q10'], "bonf_new": r['bonf_new'],
           "bh_global": r['bh_global_q10']} for r in results]
json.dump(frozen, open(BASE / 'frozen_rules.json', 'w'), indent=1)
json.dump({"variants": results, "family": {"m_new_with_p": m_new,
           "bonf_new_alpha": bonf_new, "m_global_with_p": len(combined),
           "prior_p_count": len(prior_p),
           "smallest_new_p": (min([p for p in pvals if p is not None]) if any(p is not None for p in pvals) else None),
           "smallest_global_p": (min(combined) if combined else None),
           "n_new_bh_pass": int(sum(flags)),
           "n_new_bh_global_pass": int(sum(1 for v in glob_pass.values() if v))}},
          open(BASE / 'discovery_results.json', 'w'), indent=1)

print(f"disc n={len(disc)} games={disc['game_key'].nunique()} dates={disc['placed_date'].nunique()} "
      f"{disc['placed_date'].min()}..{disc['placed_date'].max()}")
print(f"kalshi n={len(kal)} games={kal['game'].nunique()}")
print(f"prior rules={len(prior_rules)} prior p={len(prior_p)}")
for r in results:
    d = r['discovery']
    print(f"{r['id']} {r['rule']:55s} n={d['n']:4d} hit={d['hit']} px={d['price']} "
          f"edge={d['edge']} p={d['p']} folds={r['folds']['valid']}v stable={r['folds']['stable']}")
print(f"m_new={m_new} bonf_alpha={bonf_new} m_global={len(combined)} "
      f"smallest_new={min([p for p in pvals if p is not None], default=None)}")
print("wrote discovery_results.json, frozen_rules.json, multiple_testing_ledger_r4.jsonl")
