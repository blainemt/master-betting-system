# Selected-leg overconfidence by side. Pre-stated: pattern counts as independently replicated only if
# selected unders (side=no) over-predict (mean p - hit) by >=5 pts on BOTH Nov 5 and Nov 9 separately,
# with Wilson 95% upper bound of hit rate < mean p on the larger date.
import json
exec(open('../sameteam_logo_2026-11-10/base.py').read())
out={}
for name,m in [('2026-11-05',train_menu),('2026-11-09',test_menu)]:
    for side in ('yes','no'):
        for sel in (True,False):
            rs=[r for r in m if r['side']==side and r['selected']==sel]
            if not rs: continue
            n=len(rs); h=sum(r['y'] for r in rs); mp=sum(r['p_model'] for r in rs)/n
            mk=[r for r in rs if r['p_mkt'] is not None]
            mm=sum(r['p_mkt'] for r in mk)/len(mk) if mk else None
            w=wilson(h,n); lo,hi=w['lo'],w['hi']
            out[f"{name}|{side}|{'sel' if sel else 'unsel'}"]=dict(n=n,games=len({r['event_id'] for r in rs}),hit=h/n,mean_p=mp,gap=mp-h/n,wilson=[lo,hi],mean_mkt=mm,n_mkt=len(mk))
for k,v in out.items(): print(k, v['n'], v['games'], 'hit %.3f p %.3f gap %+.3f mkt %s'%(v['hit'],v['mean_p'],v['gap'], None if v['mean_mkt'] is None else round(v['mean_mkt'],3)), [round(x,3) for x in v['wilson']])
json.dump(out,open('result.json','w'),indent=1)
