import os, sys, json
os.environ['AGENT37_INPUT_DIR'] = os.path.abspath('afl5_inputs')
sys.path.insert(0, '.')
import numpy as np, pandas as pd
import afl5_worker as W
T = W.load_real()
# keep unpriced legs: shard pair stats did not drop them
out = {}
scopes = {
 25: ('pregame tickets, all asks', T[T.pregame]),
 27: ('pregame tickets, legs ask>=0.80', T[T.pregame & (T.ask >= 0.80)]),
 31: ('pregame tickets Dec 1-26', T[T.pregame & (T.game_date >= '2026-12-01')]),
}
for s, (name, X) in scopes.items():
    for key, fn in (('pairwise_basic', W.relation_basic), ('pairwise_stat_side', W.relation_stat)):
        P = W.pair_stats(X, fn)
        for rel, g in P.groupby('relation'):
            if len(g) < 5: continue
            ba = g.bust_a.values.astype(float); bb = g.bust_b.values.astype(float)
            pbar = np.concatenate([ba, bb]).mean()
            ex = ba * bb - pbar ** 2
            dt = W.cluster_mean_t(ex, g.date.values)
            gt = W.cluster_mean_t(ex, g.game.values)
            out[f'{s}|{key}|{rel}'] = dict(scope=name, pairs=int(len(g)), games=int(g.game.nunique()), dates=int(g.date.nunique()),
                                           cobust_excess=float(ex.mean()), t_game=gt['t'], t_date=dt['t'], p_date=dt['p'])
json.dump(out, open('/tmp/afl5_pair_date.json', 'w'), indent=1)
for k, v in out.items():
    if v['t_game'] is not None and abs(v['t_game']) >= 2:
        print(k, v['pairs'], v['games'], v['dates'], round(v['cobust_excess'], 4), 'tg', round(v['t_game'], 2), 'td', None if v['t_date'] is None else round(v['t_date'], 2))
