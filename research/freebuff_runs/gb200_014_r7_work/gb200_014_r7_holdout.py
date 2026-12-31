"""GB200-014 r7 holdout: score the frozen rules once on the untouched
2026-12-28+ holdout (real legs only; kalshi/fs sources have no holdout coverage),
then apply the verdict rule fixed before scoring."""
import json
import sys

sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from gb200_014_r7_rules import BASE, cell_stats, folds_of, load_hold

MIN_N, MIN_GAMES = 10, 5


def main():
    disc = json.loads((BASE / 'discovery_results.json').read_text())
    frozen = json.loads((BASE / 'frozen_rules.json').read_text())
    disc_by_id = {r['id']: r for r in disc['variants']}

    hold = load_hold()
    assert (hold['placed_date'].astype(str) >= '2026-12-28').all(), "holdout cut violated!"

    results = []
    for fr in frozen:
        vid, rule, src = fr['id'], fr['rule'], fr['source']
        d = disc_by_id[vid]['discovery']
        dfolds = disc_by_id[vid]['folds']
        if src != 'real':
            hst = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
                   "z": None, "p": None, "games": 0, "dates": 0}
            hfolds = None
        else:
            # re-evaluate the frozen predicate on holdout rows
            from gb200_014_r7_rules import VARIANTS
            pred = {v[0]: v[2] for v in VARIANTS}[vid]
            sub = hold[pred(hold)]
            hst = cell_stats(sub, 'hit', 'price', 'game_key')
            hfolds = None

        # verdict rule (fixed before scoring)
        disc_ok_mult = bool(disc_by_id[vid]['bh_q10_new'] or disc_by_id[vid]['bonferroni_new'])
        disc_stable = bool(dfolds['stable'])
        h_n, h_g = hst['n'], hst['games']
        same_sign = (d['edge'] is not None and hst['edge'] is not None
                     and ((d['edge'] > 0) == (hst['edge'] > 0)))
        if h_n >= MIN_N and h_g >= MIN_GAMES:
            if disc_ok_mult and disc_stable and same_sign and hst['p'] is not None and hst['p'] <= 0.10:
                verdict = 'CONFIRMED'
            else:
                verdict = 'NOT CONFIRMED'
        else:
            verdict = 'INCONCLUSIVE'
        results.append({'id': vid, 'rule': rule, 'source': src,
                        'discovery': d, 'folds': dfolds,
                        'holdout': hst, 'verdict': verdict,
                        'same_sign': same_sign})

    out = {'variant_count': len(results),
           'verdict_counts': {v: sum(1 for r in results if r['verdict'] == v)
                              for v in ['CONFIRMED', 'NOT CONFIRMED', 'INCONCLUSIVE']},
           'holdout_n_total': int(len(hold)),
           'variants': results}
    (BASE / 'holdout_results.json').write_text(json.dumps(out, indent=1))

    print(json.dumps({k: v for k, v in out.items() if k != 'variants'}, indent=1))
    for r in results:
        h = r['holdout']
        print(f"{r['id']:4s} {r['rule'][:52]:54s} hold n={h['n']:3d} g={h['games']:2d} "
              f"hit={h['hit']} price={h['price']} edge={h['edge']} p={h['p']} "
              f"-> {r['verdict']}")


if __name__ == '__main__':
    main()
