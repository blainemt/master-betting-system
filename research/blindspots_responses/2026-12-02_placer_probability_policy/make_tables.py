import json
R=json.load(open('results.json'))['scores']
keys=['model_p (served/raw)','cal_p (cal_prob NBA w=0.13)','pool.py cal_p (YES cal_prob, NO raw)','ask','ask-0.015','pooled blend (train OLS)']
out=[]
for win in ['ALL Nov6-29','TRAIN Nov6-20 (blend fit here: in-sample)','CHECK Nov21-27','LAST2 Nov28-29','OOS (check+last2) Nov21-29']:
    r=R['A_gate_model_p(served) | '+win]
    out.append(f"\n**{win}** — n={r['n']} legs, {r['games']} games, hit {r['hit']:.4f}; y-model {r['y_minus_model'][0]:+.4f} [{r['y_minus_model'][1]:+.4f},{r['y_minus_model'][2]:+.4f}], y-ask {r['y_minus_ask'][0]:+.4f} [{r['y_minus_ask'][1]:+.4f},{r['y_minus_ask'][2]:+.4f}]\n")
    out.append('| probability | Brier | ΔBrier vs ask [95% CI] | log loss | ΔLL vs ask [95% CI] |\n|---|---:|---|---:|---|')
    for k in keys:
        v=r[k]; b=v['d_brier_vs_ask']; l=v['d_ll_vs_ask']
        out.append(f"| {k} | {v['brier']:.5f} | {b[0]:+.5f} [{b[1]:+.5f}, {b[2]:+.5f}] | {v['logloss']:.5f} | {l[0]:+.5f} [{l[1]:+.5f}, {l[2]:+.5f}] |")
open('tables.md','w').write('\n'.join(out)+'\n')
