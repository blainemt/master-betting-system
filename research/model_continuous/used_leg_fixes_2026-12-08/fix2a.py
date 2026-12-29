"""MR-37 Fix 2 part (a): fit flat role-points cut on 2023-25, score on 2026-27 synthetic. Read-only on committed pkl."""
import json, numpy as np, pandas as pd
B=2000; SEED=20261203
N='/workspace/master-betting/research/model_continuous/nba_highp_recal_2026-12-04/'
H=pd.read_pickle(N+'hist_legs.pkl'); H=H[H.market=='player_points']
S=pd.read_pickle(N+'legs26.pkl'); S=S[S.market=='player_points'].copy()
def ll(p,y): p=np.clip(p,.01,.99); return -(y*np.log(p)+(1-y)*np.log(1-p))
Hr=H[(H.line<15)]
fit={}
for nm,ss in [('FINAL_2023-25',[2023,2024,2025]),('LOSO_no2023',[2024,2025]),('LOSO_no2024',[2023,2025]),('LOSO_no2025',[2023,2024])]:
    t=Hr[Hr.season.isin(ss)]; t80=t[t.p_tc>=.80]; t75=t[t.p_tc>=.75]
    fit[nm]=dict(delta80=float((t80.y-t80.p_tc).mean()),n80=int(len(t80)),games80=int(t80.gid.nunique()),delta75=float((t75.y-t75.p_tc).mean()),n75=int(len(t75)))
print(json.dumps(fit,indent=1))
d80=fit['FINAL_2023-25']['delta80']; d75=fit['FINAL_2023-25']['delta75']
# LOSO season check on held season
for s,nm in [(2023,'LOSO_no2023'),(2024,'LOSO_no2024'),(2025,'LOSO_no2025')]:
    t=Hr[(Hr.season==s)&(Hr.p_tc>=.80)]; d=fit[nm]['delta80']; fit[nm]['heldout_gap_before_pp']=float((t.y-t.p_tc).mean()*100); fit[nm]['heldout_gap_after_pp']=float((t.y-(t.p_tc+d)).mean()*100)
    fit[nm]['heldout_dLL']=float((ll(t.p_tc.values,t.y.values)-ll((t.p_tc+d).values,t.y.values)).mean())
def boot(stat,df,key):
    rng=np.random.default_rng(SEED); g,inv=np.unique(df[key].values,return_inverse=True); idx=[np.where(inv==i)[0] for i in range(len(g))]
    pt=stat(df); out=np.empty(B)
    for b in range(B):
        s=rng.integers(0,len(g),len(g)); out[b]=stat(df.iloc[np.concatenate([idx[i] for i in s])])
    return [round(float(pt),6),round(float(np.percentile(out,2.5)),6),round(float(np.percentile(out,97.5)),6)],out
def score(S,label,ycol,mask,delta,thr=.80):
    T=S[mask&(S.line<15)&(S.p_tc>=thr)].copy(); T['pp']=T.p_tc+delta; T['y']=T[ycol]
    R=dict(label=label,delta=delta,n=int(len(T)),games=int(T.gid.nunique()))
    R['gap_before_pp'],_=boot(lambda d:(d.y-d.p_tc).mean()*100,T,'gid'); R['gap_after_pp_all']=None
    R['dLL'],o=boot(lambda d:(ll(d.p_tc.values,d.y.values)-ll(d.pp.values,d.y.values)).mean(),T,'gid'); R['p_onesided']=float((np.sum(o<=0)+1)/(len(o)+1))
    R['dBrier'],_=boot(lambda d:(((d.p_tc-d.y)**2)-((d.pp-d.y)**2)).mean(),T,'gid')
    sv=T[T.pp>=thr]; dr=T[T.pp<thr]
    R['dropped_below_thr']=int(len(dr)); R['dropped_hit']=float(dr.y.mean()) if len(dr) else None; R['survivor_n']=int(len(sv)); R['survivor_hit']=float(sv.y.mean()); R['pre_hit']=float(T.y.mean()); R['pre_p']=float(T.p_tc.mean())
    R['survivor_gap_after_pp'],_=boot(lambda d:((d.y-d.pp)[d.pp>=thr]).mean()*100,T,'gid')
    R['survivor_minus_pre_hit_pp'],_=boot(lambda d:(d.y[d.pp>=thr].mean()-d.y.mean())*100,T,'gid')
    return R
# 2026-27 synthetic. played-only primary: astat=='ok'; y: hitv. scratch-as-loss: nomatch/dnp/min0 -> loss
print(S.astat.value_counts().to_dict())
S['y_played']=S.hitv; S['y_scr']=np.where(S.astat=='ok',S.hitv,0.0)
mp=(S.astat=='ok'); ma=S.astat.isin(['ok','dnp','min0','nomatch'])
out=dict(fit=fit)
for dn,d in [('delta80',d80),('delta75',d75)]:
    out[f'synthetic_played_{dn}']=score(S,'synthetic 2026-27 played-only',  'y_played',mp,d)
    out[f'synthetic_scratchloss_{dn}']=score(S,'synthetic 2026-27 scratch=loss','y_scr',ma,d)
# .75-.80 band, and star control (no cut) gap
T=S[mp&(S.line<15)&(S.p_tc>=.75)&(S.p_tc<.80)]; out['role_75_80_gap_pp'],_=boot(lambda d:(d.hitv-d.p_tc).mean()*100,T,'gid'); out['role_75_80_n']=int(len(T))
T=S[mp&(S.line>=15)&(S.p_tc>=.80)]; out['star_ge80_gap_pp'],_=boot(lambda d:(d.hitv-d.p_tc).mean()*100,T,'gid'); out['star_ge80_n']=int(len(T))
# by date to see stability
S['d']=S.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); T=S[mp&(S.line<15)&(S.p_tc>=.80)]
out['role_by_month']={k:dict(n=int(len(v)),gap_pp=float((v.hitv-v.p_tc).mean()*100)) for k,v in T.groupby(T.d.str[:7])}
json.dump(out,open('results_fix2a.json','w'),indent=1,default=float)
print(json.dumps({k:v for k,v in out.items() if k!='fit'},indent=1,default=float))
