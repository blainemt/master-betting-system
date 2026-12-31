"""GB200-014 r7 discovery: score new NHL sub-market variants on discovery only,
assert novelty vs prior lane rules + sweep cells, freeze rules, BH/Bonferroni ledger."""
import json
import sys

import pandas as pd

sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from gb200_014_r7_rules import (BASE, FOLD_CUTS_FS, FOLD_CUTS_KALSHI, FOLD_CUTS_REAL,
                               VARIANTS, bh_flags, cell_stats, collect_prior_p_and_rules,
                               folds_of, load_disc, load_fs, load_kalshi)

MIN_N = 0  # prior r1-r5 passes scored all pre-specified cells; n is reported honestly


def main():
    prior_ps, prior_rules = collect_prior_p_and_rules()
    disc = load_disc()
    k = load_kalshi()
    fs = load_fs()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), "discovery leak!"

    frames = {'real': disc, 'kalshi': k, 'fs': fs}
    date_cols = {'real': 'placed_date', 'kalshi': 'date', 'fs': 'date'}
    hit_cols = {'real': 'hit', 'kalshi': 'outcome_hit', 'fs': 'hit'}
    price_cols = {'real': 'price', 'kalshi': 'ask', 'fs': 'ask'}
    game_cols = {'real': 'game_key', 'kalshi': 'game', 'fs': 'gid'}
    cuts = {'real': FOLD_CUTS_REAL, 'kalshi': FOLD_CUTS_KALSHI, 'fs': FOLD_CUTS_FS}

    results, new_ps, new_rules = [], [], []
    collisions = []
    for vid, rule, pred, src in VARIANTS:
        if rule in prior_rules:
            collisions.append(rule)
        df = frames[src]
        mask = pred(df)
        sub = df[mask]
        st = cell_stats(sub, hit_cols[src], price_cols[src], game_cols[src])
        fo = folds_of(sub, date_cols[src], cuts[src], hit_cols[src],
                      price_cols[src], game_cols[src])
        results.append({'id': vid, 'rule': rule, 'source': src, 'discovery': st,
                        'folds': fo})
        new_ps.append(st['p'])
        new_rules.append(rule)

    if collisions:
        raise SystemExit(f"NOVELTY VIOLATION: {collisions}")

    # BH / Bonferroni on the new family
    valid_idx = [i for i, p in enumerate(new_ps) if p is not None]
    m_new = len(valid_idx)
    bh_new, _ = bh_flags(new_ps, q=0.10)
    bonf_new = [p is not None and p <= 0.05 / m_new for p in new_ps]
    for i, r in enumerate(results):
        r['bh_q10_new'] = bool(bh_new[i])
        r['bonferroni_new'] = bool(bonf_new[i])

    # global family = prior p's + new p's
    all_ps = list(prior_ps) + [p for p in new_ps if p is not None]
    m_glob = len(all_ps)
    bh_glob, _ = bh_flags(all_ps, q=0.10)
    glob_flags = bh_glob[len(prior_ps):]
    smallest_prior = min(prior_ps) if prior_ps else None
    smallest_new = min((p for p in new_ps if p is not None), default=None)
    rank1_glob = 0.10 / m_glob
    rank1_new = 0.10 / m_new if m_new else None

    out = {
        'variant_count_new': len(results),
        'variant_count_new_with_p': m_new,
        'prior_p_count': len(prior_ps),
        'global_p_count': m_glob,
        'smallest_prior_p': smallest_prior,
        'smallest_new_p': smallest_new,
        'bh_rank1_new': rank1_new,
        'bh_rank1_global': rank1_glob,
        'bonferroni_new': 0.05 / m_new if m_new else None,
        'bonferroni_global': 0.05 / m_glob,
        'new_family_pass_bh': int(sum(bh_new)),
        'new_family_pass_bonf': int(sum(bonf_new)),
        'global_pass_new': int(sum(glob_flags)),
        'prior_rule_strings': len(prior_rules),
        'discovery_n': int(len(disc)),
        'discovery_games': int(disc.game_key.nunique()),
        'discovery_dates': int(disc.placed_date.nunique()),
        'variants': results,
    }
    (BASE / 'discovery_results.json').write_text(json.dumps(out, indent=1))
    # freeze rules (id, rule, source) for one-time holdout scoring
    frozen = [{'id': vid, 'rule': rule, 'source': src} for vid, rule, _, src in VARIANTS]
    (BASE / 'frozen_rules.json').write_text(json.dumps(frozen, indent=1))

    # multiple-testing ledger
    with open(BASE / 'multiple_testing_ledger_r7.jsonl', 'w') as fh:
        for i, r in enumerate(results):
            fh.write(json.dumps({
                'id': r['id'], 'rule': r['rule'], 'source': r['source'],
                'n': r['discovery']['n'], 'games': r['discovery']['games'],
                'hit': r['discovery']['hit'], 'price': r['discovery']['price'],
                'edge': r['discovery']['edge'], 'p': r['discovery']['p'],
                'folds_valid': r['folds']['valid'], 'folds_stable': r['folds']['stable'],
                'bh_q10_new': r['bh_q10_new'], 'bonferroni_new': r['bonferroni_new'],
                'global_family_size': m_glob,
            }) + '\n')

    print(json.dumps({k2: v for k2, v in out.items() if k2 != 'variants'}, indent=1))
    for r in results:
        d = r['discovery']
        print(f"{r['id']:4s} {r['rule'][:52]:54s} n={d['n']:4d} g={d['games']:3d} "
              f"hit={d['hit']} price={d['price']} edge={d['edge']} p={d['p']} "
              f"folds={r['folds']['valid']} stable={r['folds']['stable']}")


if __name__ == '__main__':
    main()
