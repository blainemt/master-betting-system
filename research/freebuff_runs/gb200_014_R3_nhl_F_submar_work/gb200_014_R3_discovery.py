"""GB200-014 R3 discovery: score 27 new NHL sub-market variants on discovery only,
assert novelty vs prior lane rules + sweep cells + adjacent lane exact rules, freeze rules,
write BH/Bonferroni ledger."""
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
from gb200_014_R3_rules import (FOLD_CUTS_FS, FOLD_CUTS_KALSHI, FOLD_CUTS_REAL,
                               VARIANTS, bh_flags, cell_stats, collect_prior, folds_of,
                               load_disc, load_fs, load_kalshi)


def main():
    prior_ps, prior_rules, other_exact = collect_prior()
    disc = load_disc()
    k = load_kalshi()
    fs = load_fs()
    assert (disc['placed_date'].astype(str) < '2026-12-28').all(), 'discovery leak!'

    frames = {'real': disc, 'kalshi': k, 'fs': fs}
    date_cols = {'real': 'placed_date', 'kalshi': 'date', 'fs': 'date'}
    hit_cols = {'real': 'hit', 'kalshi': 'outcome_hit', 'fs': 'hit'}
    price_cols = {'real': 'price', 'kalshi': 'ask', 'fs': 'ask'}
    game_cols = {'real': 'game_key', 'kalshi': 'game', 'fs': 'gid'}
    cuts = {'real': FOLD_CUTS_REAL, 'kalshi': FOLD_CUTS_KALSHI, 'fs': FOLD_CUTS_FS}

    results, new_ps = [], []
    collisions = []
    for vid, rule, pred, src in VARIANTS:
        if rule in prior_rules:
            collisions.append(('lane014', rule))
        if rule in other_exact:
            collisions.append(('lane009_exact', rule))
        df = frames[src]
        sub = df[pred(df)]
        st = cell_stats(sub, hit_cols[src], price_cols[src], game_cols[src])
        fo = folds_of(sub, date_cols[src], cuts[src], hit_cols[src],
                      price_cols[src], game_cols[src])
        results.append({'id': vid, 'rule': rule, 'source': src,
                        'discovery': st, 'folds': fo})
        new_ps.append(st['p'])

    if collisions:
        raise SystemExit(f'NOVELTY VIOLATION: {collisions}')

    valid_idx = [i for i, p in enumerate(new_ps) if p is not None]
    m_new = len(valid_idx)
    bh_new, _ = bh_flags(new_ps, q=0.10)
    bonf_new = [p is not None and p <= 0.05 / m_new for p in new_ps]
    for i, r in enumerate(results):
        r['bh_q10_new'] = bool(bh_new[i])
        r['bonferroni_new'] = bool(bonf_new[i])

    all_ps = list(prior_ps) + [p for p in new_ps if p is not None]
    m_glob = len(all_ps)
    bh_glob, _ = bh_flags(all_ps, q=0.10)
    glob_flags = bh_glob[len(prior_ps):]
    for i, r in enumerate(results):
        r['bh_q10_global'] = bool(glob_flags[i])
        r['bonferroni_global'] = bool(results[i]['discovery']['p'] is not None and
                                      results[i]['discovery']['p'] <= 0.05 / m_glob)

    out = {
        'variant_count_new': len(results),
        'variant_count_new_with_p': m_new,
        'prior_p_count': len(prior_ps),
        'global_p_count': m_glob,
        'smallest_prior_p': min(prior_ps) if prior_ps else None,
        'smallest_new_p': min((p for p in new_ps if p is not None), default=None),
        'bh_rank1_new': round(0.10 / m_new, 6) if m_new else None,
        'bh_rank1_global': round(0.10 / m_glob, 6),
        'bonferroni_new': round(0.05 / m_new, 6) if m_new else None,
        'bonferroni_global': round(0.05 / m_glob, 6),
        'new_family_pass_bh': int(sum(bh_new)),
        'new_family_pass_bonf': int(sum(bonf_new)),
        'global_pass_new': int(sum(glob_flags)),
        'prior_rule_strings': len(prior_rules),
        'other_lane_exact_rules': len(other_exact),
        'discovery_n': int(len(disc)),
        'discovery_games': int(disc.game_key.nunique()),
        'discovery_dates': int(disc.placed_date.nunique()),
        'kalshi_n': int(len(k)),
        'fs_n': int(len(fs)),
        'variants': results,
    }
    (BASE / 'discovery_results.json').write_text(json.dumps(out, indent=1))

    frozen = [{'id': vid, 'rule': rule, 'source': src} for vid, rule, _, src in VARIANTS]
    raw = json.dumps(frozen, sort_keys=True).encode()
    sha = hashlib.sha256(raw).hexdigest()
    (BASE / 'frozen_rules.json').write_text(json.dumps(frozen, indent=1))
    (BASE / 'frozen_rules.sha256').write_text(sha + '\n')

    with open(BASE / 'multiple_testing_ledger_r3.jsonl', 'w') as fh:
        for r in results:
            fh.write(json.dumps({
                'id': r['id'], 'rule': r['rule'], 'source': r['source'],
                'n': r['discovery']['n'], 'games': r['discovery']['games'],
                'dates': r['discovery']['dates'],
                'hit': r['discovery']['hit'], 'price': r['discovery']['price'],
                'edge': r['discovery']['edge'], 'p': r['discovery']['p'],
                'folds_valid': r['folds']['valid'], 'folds_stable': r['folds']['stable'],
                'bh_q10_new': r['bh_q10_new'], 'bonferroni_new': r['bonferroni_new'],
                'bh_q10_global': r['bh_q10_global'],
                'bonferroni_global': r['bonferroni_global'],
                'global_family_size': m_glob,
            }) + '\n')

    print(json.dumps({k2: v for k2, v in out.items() if k2 != 'variants'}, indent=1))
    print('frozen_sha256', sha)
    for r in results:
        d = r['discovery']
        print(f"{r['id']:4s} {r['rule'][:48]:50s} n={d['n']:4d} g={d['games']:3d} "
              f"d={d['dates']:2d} hit={d['hit']} price={d['price']} edge={d['edge']} "
              f"p={d['p']} folds={r['folds']['valid']} stable={r['folds']['stable']} "
              f"bh_new={r['bh_q10_new']} bonf_new={r['bonferroni_new']}")


if __name__ == '__main__':
    main()
