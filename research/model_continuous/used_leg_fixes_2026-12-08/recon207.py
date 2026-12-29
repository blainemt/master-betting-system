"""Reconcile Exp 207 gap8 shares with the MR-37 receipts autopsy; also CBB over-vs-under pooled difference. Tiny output."""
import json, numpy as np, pandas as pd
exec(open('fix1.py').read().split("res={}")[0])
U=pd.read_csv('autopsy_used_legs.csv'); U['leg']=U.t+':'+U.side
T={r['leg']:r for r in G}                      # tracker graded last-pre-tip rows (incl. seed)
U['trk']=U.leg.map(lambda k:k in T)
U['t_gap']=U.leg.map(lambda k:(T[k]['model_p']-T[k]['ask']) if k in T else np.nan)
U['pl_gap']=U.mp.astype(float)-U.ask
out=dict(distinct=len(U),matched=int(U.trk.sum()),matched_missed=int(((U.y==0)&U.trk).sum()),unmatched_missed=int(((U.y==0)&~U.trk).sum()))
for nm,col in [('gap8_at_placement',U.pl_gap),('gap8_at_tracker_last_snapshot',U.t_gap)]:
    f=(col>=.08)
    for wn,w in [('distinct',np.ones(len(U))),('instances',U.inst.values.astype(float))]:
        for pop_nm,pop in [('all',np.ones(len(U),bool)),('matched_only',U.trk.values),('Dec3-4',(U.date>='2026-12-03').values)]:
            M=pop&(U.y==0).values; H=pop&(U.y==1).values; r=f.values
            out[f'{nm}|{wn}|{pop_nm}']=dict(misses_removed=round(float((w*(M&r)).sum()/max((w*M).sum(),1)),3),hits_removed=round(float((w*(H&r)).sum()/max((w*H).sum(),1)),3),flag_rate=round(float((w*(pop&r)).sum()/max((w*pop).sum(),1)),3),flagged_miss_rate=round(float((w*(pop&r&(U.y==0).values)).sum()/max((w*(pop&r)).sum(),1)),3))
mm=U.trk&U.t_gap.notna(); out['agreement_placement_vs_tracker_gap8']=round(float(((U.pl_gap>=.08)[mm]==(U.t_gap>=.08)[mm]).mean()),3)
out['mean_gap_placement_vs_tracker']=[round(float(U.pl_gap[mm].mean()),3),round(float(U.t_gap[mm].mean()),3)]
# CBB totals over vs under, all rungs, USED, pooled difference vs cal
L=prep(ns,onerung=False); a=arrays(L); a['side']=np.array([r['side'] for r in L]); a['mk']=a['mkt']
m=(a['cal']>=.75)&(a['sport']=='ncaab')&(a['mkt']=='total'); s=sub(a,m); ov=(s['side']=='yes').astype(float)
for nm,mk in [('over',ov==1),('under',ov==0)]:
    x=sub(s,mk); pt,l,h,_=boot(lambda z:(z['y']-z['cal']).mean()*100,x); out[f'cbb_total_{nm}_hit_minus_cal_pp_allrungs']=dict(n=int(mk.sum()),games=int(len(np.unique(x['g']))),ci=[round(pt,1),round(l,1),round(h,1)])
s2=dict(s); s2['ov']=ov
pt,l,h,_=boot(lambda z:((z['y']-z['cal'])[z['ov']==1].mean()-(z['y']-z['cal'])[z['ov']==0].mean())*100,s2); out['cbb_total_over_minus_under_gap_pp']=[round(pt,1),round(l,1),round(h,1)]
# same by day of overs gap
for d in sorted(set(s['day'])):
    mm2=(s['day']==d)&(ov==1); out[f'overs_{d}']=dict(n=int(mm2.sum()),hit_minus_cal_pp=round(float((s['y'][mm2]-s['cal'][mm2]).mean()*100),1) if mm2.sum() else None)
json.dump(out,open('results_recon207.json','w'),indent=1,default=float)
for k,v in out.items(): print(k,v)
