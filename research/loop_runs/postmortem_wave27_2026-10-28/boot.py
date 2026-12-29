import random, json, math
from dataset import load
from oos import candidates, metr, lg, sg, fit_logit
rows = load()
res = {}
for h in ('2026-10-22', '2026-10-28'):
    train = [r for r in rows if r['slate'] < h]; test = [r for r in rows if r['slate'] == h]
    C = candidates(train); C.pop('_weights')
    preds = {k: [f(r) for r in test] for k, f in C.items()}
    ys = [r['y'] for r in test]; ev = [r['event_id'] for r in test]
    evs = sorted(set(ev)); idx = {e: [i for i, x in enumerate(ev) if x == e] for e in evs}
    out = {}
    for cand in ('blend_side', 'platt_side', 'blend_side_league', 'platt_side_league', 'isotonic_side'):
        for base in ('v1_model', 'market_nv'):
            d = [(preds[base][i] - ys[i]) ** 2 - (preds[cand][i] - ys[i]) ** 2 for i in range(len(ys))]
            obs = sum(d) / len(d); bs = []
            random.seed(7)
            for _ in range(2000):
                s = [i for e in random.choices(evs, k=len(evs)) for i in idx[e]]
                bs.append(sum(d[i] for i in s) / len(s))
            bs.sort(); out[f'{cand}_vs_{base}'] = dict(brier_gain=obs, ci90=(bs[100], bs[1899]), p_gain_pos=sum(b > 0 for b in bs) / len(bs))
    res[h] = dict(n=len(test), events=len(evs), comparisons=out)
json.dump(res, open('boot.json', 'w'), indent=1)
for h, v in res.items():
    print(h, v['n'], v['events'])
    for k, x in v['comparisons'].items(): print('  ', k, round(x['brier_gain'], 4), [round(a, 4) for a in x['ci90']], x['p_gain_pos'])
