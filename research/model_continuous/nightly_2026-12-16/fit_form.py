import json,subprocess,numpy as np,pandas as pd
from form_feat import build,STATS,HL
P=pd.read_pickle('/workspace/master-betting/data/nba_factors/player_features.pkl')
P=P[(P.season.isin([2023,2024,2025]))&(P['min']>0)][['gid','date','team','pid','min','pts','reb','ast','tpm','season']].dropna()
F=build(P);F.to_pickle('form_hist.pkl');print('rows',len(F),F.groupby('season').size().to_dict())
def ols(d,s,h):
    X=np.c_[np.ones(len(d)),d[f'MF{h}_{s}'],d[f'RF{h}_{s}']];b,*_=np.linalg.lstsq(X,d['y_'+s].to_numpy(),rcond=None);return b
fits={}
for s in STATS:
    tr=F[F.season.isin([2023,2024])];va=F[F.season==2025];sel={}
    for h in HL:
        b=ols(tr,s,h);X=np.c_[np.ones(len(va)),va[f'MF{h}_{s}'],va[f'RF{h}_{s}']];sel[h]=float(((va['y_'+s]-X@b)**2).mean())
    base=float(((va['y_'+s]-va['y_'+s].mean()*0)**2).mean())
    h=min(sel,key=sel.get);b=ols(F,s,h);per={int(se):ols(d,s,h).round(4).tolist() for se,d in F.groupby('season')}
    fits[s]=dict(h=h,a=float(b[0]),c_MF=float(b[1]),c_RF=float(b[2]),val_mse_by_h=sel,val_mse_zero_shift=base,per_season_a_cMF_cRF=per,n=len(F))
    print(s,fits[s])
json.dump(dict(fitted_at=subprocess.check_output(['date','-Is'],text=True).strip(),prereg='c84b07572',train='player_features.pkl seasons 2023-2025',shift='c_MF*MF_h + c_RF*RF_h (intercept not applied)',fits=fits),open('frozen_form.json','w'),indent=1)
