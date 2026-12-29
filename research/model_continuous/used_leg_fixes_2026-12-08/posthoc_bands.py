"""POST HOC (not preregistered): used-leg hit - cal by sport x band and by market, all tracker days Dec 3-7, one rung, game bootstrap."""
import sys, json, importlib.util, numpy as np
sys.argv=['x']; exec(open('fix1.py').read().split("res={}")[0])
rng_seed=SEED
a0=arrays(L1); a=sub(a0,used(a0)); out={}
def row(m,label):
    s=sub(a,m)
    if m.sum()<20: return dict(n=int(m.sum()))
    pt,l,h,_=boot(lambda x:(x['y']-x['cal']).mean()*100,s); return dict(n=int(m.sum()),games=int(len(np.unique(s['g']))),hit=round(float(s['y'].mean()),3),p=round(float(s['cal'].mean()),3),gap_pp=[round(pt,1),round(l,1),round(h,1)])
for sp in ['ncaab','nba','nhl']:
    for nm,lo,hi in [('.75-.80',.75,.80),('.80-.85',.80,.85),('.85+',.85,1.01),('>=.80',.80,1.01)]:
        out[f'{sp}|{nm}']=row((a['sport']==sp)&(a['cal']>=lo)&(a['cal']<hi),f'{sp} {nm}')
for mk in sorted(set(a['mkt'])):
    out[f'mkt {mk}|>=.75']=row(a['mkt']==mk,mk); out[f'mkt {mk}|>=.80']=row((a['mkt']==mk)&(a['cal']>=.80),mk)
gap=a['cal']-a['ask']
for sp in ['ncaab','nba','nhl']:
    out[f'{sp}|cal-ask>=.05']=row((a['sport']==sp)&(gap>=.05),'t'); out[f'{sp}|cal-ask<.05']=row((a['sport']==sp)&(gap<.05),'u')
json.dump(out,open('results_posthoc_bands.json','w'),indent=1)
for k,v in out.items(): print(k,v)
