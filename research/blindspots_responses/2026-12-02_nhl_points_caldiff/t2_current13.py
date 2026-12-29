#!/usr/bin/env python3
"""Task 2: CURRENT 13 pooled CBB priced rows, with vs without the 4 rows with model p > 0.95.
Uses the ORIGINAL metrics() from research/model_continuous/round_246/score_freeze.py (same paired model-minus-ask Brier/log loss, 2000 whole-game bootstrap draws, random.Random(20261201)).
Inputs: round_372/cumulative_inventory.json (37 included + 4 excluded). Read-only; descriptive only."""
import sys, json
R='/workspace/master-betting/research/model_continuous/'
sys.path.insert(0,R+'round_246'); import score_freeze as sf
inv=json.load(open(R+'round_372/cumulative_inventory.json'))
inc=inv['priced_included']; exc=inv['priced_excluded_outside_open_05_95']
keys=('game_id','model_p','y','ask')
strip=lambda rs:[{k:r[k] for k in keys}|{'cohort':r['cohort']} for r in rs]
inc,exc=strip(inc),strip(exc)
print('included',len(inc),'excluded',len(exc)); print('excluded rows:',[(r['game_id'],round(r['model_p'],4),r['ask'],r['y'],r['cohort']) for r in exc])
assert len({r['game_id'] for r in inc+exc})==41
# validation: reproduce original score.json n=31
base=json.load(open(R+'freeze_cumulative/score.json'))['priced_rows']
m31=sf.metrics(base); o=json.load(open(R+'freeze_cumulative/score.json'))['metrics']['priced']['all']
print('validation vs stored score.json (n=31):',all(abs(m31[k]-o[k])<1e-12 for k in ('model_minus_ask_brier','model_minus_ask_log_loss')) and all(abs(a-b)<1e-12 for a,b in zip(m31['brier_ci'],o['brier_ci'])))
res={}
def show(lbl,rs):
    m=sf.metrics(rs); res[lbl]=m
    if 'brier_ci' not in m:
        print(f"\n{lbl}: n={m['n']} hits={m['hits']} model Brier {m['model_brier']:.4f} ask Brier {m['ask_brier']:.4f} model-ask Brier {m['model_minus_ask_brier']:+.4f} LL {m['model_minus_ask_log_loss']:+.4f} (n<10: no CI by the original rule)"); return m
    print(f"\n{lbl}: n={m['n']} hits={m['hits']} mean_p={m['mean_p']:.4f} mean_ask={m['mean_ask']:.4f} hit rate={m['hits']/m['n']:.4f}\n"
          f"  model Brier {m['model_brier']:.4f} ask Brier {m['ask_brier']:.4f} | model-ask Brier {m['model_minus_ask_brier']:+.4f} CI [{m['brier_ci'][0]:+.4f},{m['brier_ci'][1]:+.4f}]\n"
          f"  model LL {m['model_log_loss']:.4f} ask LL {m['ask_log_loss']:.4f} | model-ask LL {m['model_minus_ask_log_loss']:+.4f} CI [{m['log_loss_ci'][0]:+.4f},{m['log_loss_ci'][1]:+.4f}]\n"
          f"  hit-minus-p {m['hit_minus_p']:+.4f} CI [{m['hit_minus_p_ci'][0]:+.4f},{m['hit_minus_p_ci'][1]:+.4f}]")
    return m
show('WITHOUT 4 (current published rule, 0.05<p<0.95)',inc)
show('WITH 4 (all 41 priced rows)',inc+exc)
show('the 4 alone',exc)
# by cohort and by bucket on the with-set (descriptive)
allr=inc+exc
for c in sorted({r['cohort'] for r in allr}): show('cohort '+c,[r for r in allr if r['cohort']==c])
import math
d=lambda r:(r['model_p']-r['y'])**2-(r['ask']-r['y'])**2
print('\nsum of per-game model-ask Brier diff: 37 rows %+.4f, 4 rows %+.4f; mean over 41 %+.5f vs over 37 %+.5f'%(sum(map(d,inc)),sum(map(d,exc)),sum(map(d,inc+exc))/41,sum(map(d,inc))/37))
json.dump(res,open('t2_current13_results.json','w'),indent=1)
