"""GB200-014 refill4 holdout: score frozen r4 rules ONCE on the Dec 28-29
holdout (real legs); Kalshi source ends 2026-12-26 so its holdout n=0.
Verdict rule (fixed in prior passes): CONFIRMED requires discovery
BH/Bonferroni (new family) + fold stability + holdout n>=10 and >=5 games
+ same edge sign + holdout p<=0.10; NOT CONFIRMED when holdout n>=10 and
>=5 games but discovery fails or sign does not replicate; else INCONCLUSIVE.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from gb200_014_r4_rules import BASE, VARIANTS, cell_stats, load_hold

frozen = {r['id']: r for r in json.load(open(BASE / 'frozen_rules.json'))}
pred_by_id = {vid: pred for vid, rule, pred, src in VARIANTS}
src_by_id = {vid: src for vid, rule, pred, src in VARIANTS}

hold = load_hold()
out = []
for vid, rule, pred, src in VARIANTS:
    fr = frozen[vid]
    if src == 'real':
        sub = hold[pred_by_id[vid](hold)]
        st = cell_stats(sub, 'hit', 'price', 'game_key')
    else:
        st = {"n": 0, "hits": 0, "hit": None, "price": None, "edge": None,
              "z": None, "p": None, "games": 0, "dates": 0}
    disc_edge = fr['disc_edge']
    same_sign = (st['edge'] is not None and disc_edge is not None
                 and (st['edge'] > 0) == (disc_edge > 0) and disc_edge != 0 and st['edge'] != 0)
    big = st['n'] >= 10 and st['games'] >= 5
    disc_ok = bool(fr['bh_new'] or fr['bonf_new']) and bool(fr['fold_stable'])
    if big and disc_ok and same_sign and st['p'] is not None and st['p'] <= 0.10:
        verdict = 'CONFIRMED'
    elif big:
        verdict = 'NOT CONFIRMED'
    else:
        verdict = 'INCONCLUSIVE'
    out.append({"id": vid, "rule": rule, "source": src, "holdout": st,
                "disc_edge": disc_edge, "same_sign": bool(same_sign),
                "verdict": verdict})

json.dump({"variants": out}, open(BASE / 'holdout_results.json', 'w'), indent=1)
print(f"hold n={len(hold)} games={hold['game_key'].nunique()} dates={sorted(hold['placed_date'].unique())}")
for r in out:
    h = r['holdout']
    print(f"{r['id']} {r['rule']:55s} hold_n={h['n']:3d} hit={h['hit']} px={h['price']} "
          f"edge={h['edge']} p={h['p']} games={h['games']} -> {r['verdict']}")
from collections import Counter
print(Counter(r['verdict'] for r in out))
print("wrote holdout_results.json")
