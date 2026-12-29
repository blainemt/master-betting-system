"""POST HOC (not preregistered): hit - p by (p - ask) sign on placed receipts (by date) and tracker USED legs (by day/sport)."""
import json, numpy as np, pandas as pd
exec(open('fix1.py').read().split("res={}")[0])
out={}
U=pd.read_csv('autopsy_used_legs.csv'); U['d']=U.p-U.ask
def tb(df,key):
    return {str(k):dict(n=int(len(v)),missed=int((v.y==0).sum()),hit=round(float(v.y.mean()),3),p=round(float(v.p.mean()),3),gap_pp=round(float((v.y.mean()-v.p.mean())*100),1)) for k,v in df.groupby(key)}
U['cls']=np.where(U.d>=0,'p>=ask (model-cheap)','p<ask')
out['receipts_by_cls']=tb(U,'cls'); out['receipts_by_date_cls']=tb(U,['date','cls']); out['receipts_by_sport_cls']=tb(U,['sport','cls'])
# share of misses/hits a "require ask>p" rule removes (receipts)
M=U.y==0; H=U.y==1; rm=U.d>=0
out['receipts_rule_drop_p>=ask']=dict(misses_removed=f'{int((M&rm).sum())}/{int(M.sum())}',hits_removed=f'{int((H&rm).sum())}/{int(H.sum())}',survivor_hit=round(float(U.y[~rm].mean()),3),pre_hit=round(float(U.y.mean()),3))
d3=U.date>='2026-12-03'; out['receipts_rule_Dec3-4']=dict(misses_removed=f'{int((M&rm&d3).sum())}/{int((M&d3).sum())}',hits_removed=f'{int((H&rm&d3).sum())}/{int((H&d3).sum())}')
# tracker USED legs, one rung, by sign of cal-ask, by day and sport, game-clustered CI on the two groups
a0=arrays(L1); a=sub(a0,used(a0)); dd=a['cal']-a['ask']
for nm,m in [('cal>=ask',dd>=0),('cal<ask',dd<0)]:
    s=sub(a,m); pt,l,h,_=boot(lambda x:(x['y']-x['cal']).mean()*100,s); out[f'tracker_{nm}']=dict(n=int(m.sum()),games=int(len(np.unique(s['g']))),hit=round(float(s['y'].mean()),3),p=round(float(s['cal'].mean()),3),gap_pp=[round(pt,1),round(l,1),round(h,1)])
    for sp in ['nba','ncaab','nhl']:
        mm=m&(a['sport']==sp); 
        if mm.sum()>=20:
            x=sub(a,mm); pt,l,h,_=boot(lambda z:(z['y']-z['cal']).mean()*100,x); out[f'tracker_{nm}_{sp}']=dict(n=int(mm.sum()),hit=round(float(x['y'].mean()),3),p=round(float(x['cal'].mean()),3),gap_pp=[round(pt,1),round(l,1),round(h,1)])
    for d_ in sorted(set(a['day'])):
        mm=m&(a['day']==d_); out[f'tracker_{nm}_{d_}']=dict(n=int(mm.sum()),gap_pp=round(float((a['y'][mm]-a['cal'][mm]).mean()*100),1) if mm.sum() else None)
Mt=a['y']==0; Ht=a['y']==1; r=dd>=0
out['tracker_rule_drop_cal>=ask']=dict(misses_removed=f'{int((Mt&r).sum())}/{int(Mt.sum())}',hits_removed=f'{int((Ht&r).sum())}/{int(Ht.sum())}',survivor_hit=round(float(a['y'][~r].mean()),3),pre_hit=round(float(a['y'].mean()),3))
json.dump(out,open('results_posthoc_askrule.json','w'),indent=1,default=float)
for k,v in out.items(): print(k,json.dumps(v,default=float))
