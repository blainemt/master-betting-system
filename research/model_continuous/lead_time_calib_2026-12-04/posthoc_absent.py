"""POST-HOC (not in PREREG): treat F legs whose player is explicit DNP OR absent from the ESPN box (nomatch; mostly inactive scratches, a few name mismatches) as losses.
Same bootstrap, fresh RNG seed 20261203. Descriptive."""
import re
src=open('/workspace/master-betting/research/model_continuous/lead_time_calib_2026-12-04/score.py').read()
head=src.split('# ---------------- helpers')[0]
exec(head)
exec('# ---------------- helpers'+src.split('# ---------------- helpers')[1].split('res={}')[0])
L['y_abs0']=L.y.copy(); L.loc[L.astat.isin(['dnp','nomatch']),'y_abs0']=0.0
isE=lambda x:x.early_class=='EARLY'; isN=lambda x:x.early_class=='NC'
X=L[(L.pc>=0.80)&(L.src=='F')&L.y_abs0.notna()]
out={}
out['F_early_vs_NC']=contrast(X,isE,isN,ycol='y_abs0',label='POSTHOC F early(T-6h,T-2h) vs NC, absent=loss'); pr(out['F_early_vs_NC'])
for bk in ['F:T-6h','F:T-2h','F:T-60m']:
    out[bk]=contrast(X,lambda x,bk=bk:x.bucket==bk,lambda x:x.bucket=='F:NC',ycol='y_abs0',label=f'POSTHOC {bk} vs NC absent=loss'); pr(out[bk])
# absent rate per bucket among selected legs (leg-level) and per anchor
for bk in ['F:T-6h','F:T-2h','F:T-60m','F:NC']:
    x=L[(L.pc>=0.80)&(L.bucket==bk)]; pr(bk,'selected legs',len(x),'absent/dnp share',round(float(x.astat.isin(['dnp','nomatch']).mean()),4))
import json as _j; _j.dump(out,open('/workspace/master-betting/research/model_continuous/lead_time_calib_2026-12-04/results_posthoc_absent.json','w'),indent=1,default=str)
