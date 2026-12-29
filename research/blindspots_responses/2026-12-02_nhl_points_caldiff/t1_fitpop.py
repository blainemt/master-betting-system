#!/usr/bin/env python3
"""Task 1 part 3: what population was w=0.35 fit on (calib_replication_2026-11-28/replicate.py load(False)) vs the HP pool population. Read-only."""
import sys, json, gzip, glob, os, numpy as np
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); sys.path.insert(0,ROOT+'/research/calib_replication_2026-11-28')
import replicate as R
def pop(both):
    rows=[]
    for dd in sorted(glob.glob(f'{ROOT}/data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*')):
        fs=sorted(glob.glob(dd+'/leg_grades_*.json.gz'))
        if not fs: continue
        night=os.path.basename(dd)
        for l in json.load(gzip.open(fs[-1])):
            if l.get('league')!='nhl' or l.get('grade') not in('win','loss'): continue
            p,a=l.get('model_p'),l.get('ask')
            if p is None or a is None or not(0<a<1) or not(0<=p<=1): continue
            rows.append(dict(night=night,ticker=l['ticker'],side=l['side'],market=l['market'],mt=l.get('market_type'),p=float(p),a=float(a),y=int(l['grade']=='win')))
    return rows
allr=pop(True)
# pick-side (as replicate.load(False)): per ticker keep row with larger model p
best={}
for r in allr:
    if r['ticker'] not in best or r['p']>best[r['ticker']]['p']: best[r['ticker']]=r
pick=list(best.values())
def desc(lbl,rs):
    p=np.array([r['p'] for r in rs]);a=np.array([r['a'] for r in rs]);y=np.array([r['y'] for r in rs],float)
    print(f'{lbl:34s} n={len(rs):5d} nights={len({r["night"] for r in rs}):2d} yes%={np.mean([r["side"]=="yes" for r in rs]):.2f} pts%={np.mean([r["market"]=="PROP:player_points" for r in rs]):.2f} hit={y.mean():.3f} ask={a.mean():.3f} model={p.mean():.3f} bestw(ll)={R.fit_w(p,a,y):.2f}')
fit_nights=lambda rs,cut:[r for r in rs if r['night']<=cut]
print('Fit population as of the Nov 28 promotion (nights <= Nov 27):'); desc('pick-side, all NHL props',fit_nights(pick,'2026-11-27'))
print('Same, points only',); desc('pick-side, points only',[r for r in fit_nights(pick,'2026-11-27') if r['market']=='PROP:player_points'])
print('\nAll paper NHL legs, both sides:'); desc('both sides, nights<=Nov27',fit_nights(allr,'2026-11-27'))
yes=[r for r in allr if r['side']=='yes' and r['market']=='PROP:player_points' and .5<=r['a']<=.94]
print('\nHP-pool-like population (paper trial, YES points ask .50-.94):')
desc('nights<=Nov27',fit_nights(yes,'2026-11-27')); desc('nights Nov28-30',[r for r in yes if r['night']>'2026-11-27']); desc('all nights',yes)
print('\nPick-side population by side/market type:')
for s in('yes','no'): desc(f'pick-side {s}',[r for r in pick if r['side']==s and r['night']<='2026-11-27'])
