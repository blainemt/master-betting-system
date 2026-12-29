# MR-54 run.py: see PREREG.md (committed 4f34f43f1). Read-only on data/. Writes results.json.
import json, sys
import numpy as np, pandas as pd
from scipy.special import ndtr, ndtri
from scipy.optimize import brentq
D='research/model_continuous/mr54_cbb_phase_margin_shrink_2026-12-10/'
B=2000; rng=np.random.default_rng(20261210)
CL=lambda p: np.clip(p,1e-6,1-1e-6)
def ll(y,p): p=CL(p); return -(y*np.log(p)+(1-y)*np.log(1-p))
SDM={10:11.55,11:11.55,12:11.55,1:11.01,2:11.01,3:10.9,4:10.9}

def power_p(hml,aml):
    imp=lambda x: np.where(x<0,-x/(-x+100),100/(x+100))
    hml=np.asarray(hml,float); aml=np.asarray(aml,float)
    ok=np.isfinite(hml)&np.isfinite(aml)&(np.abs(hml)>=100)&(np.abs(aml)>=100)
    ph=np.where(ok,imp(np.where(ok,hml,-110)),np.nan); pa=np.where(ok,imp(np.where(ok,aml,-110)),np.nan)
    ov=ph+pa; ok=ok&(ov>=0.99)&(ov<=1.25)
    out=np.full(len(hml),np.nan)
    for i in np.where(ok)[0]:
        k=brentq(lambda kk: ph[i]**kk+pa[i]**kk-1,0.1,5.0); out[i]=ph[i]**k
    return out

# ---------------- load ----------------
o=pd.read_parquet('data/cbb/oos_predictions.parquet')
o=o[['game_id','season','start_utc','p_home_win','mean_margin','sd_margin','home_score','away_score','home_spread','home_ml','away_ml']].reset_index(drop=True)
t=o.start_utc.dt.tz_convert('America/Los_Angeles'); o['pdate']=t.dt.strftime('%Y-%m-%d'); o['mon']=t.dt.month
o['ph']=np.where(o.mon.isin([11,12]),'ND',np.where(o.mon.isin([1,2,3]),'JM','OTHER'))
o['margin']=o.home_score-o.away_score
assert (o.margin!=0).all()
o['y']=(o.margin>0).astype(float)
o['mkt']=-o.home_spread; o['hasS']=o.mkt.notna()
o['p_pow']=power_p(o.home_ml.values,o.away_ml.values); o['hasM']=o.p_pow.notna()
o['m_ml']=o.sd_margin*ndtri(CL(o.p_pow))
o['sd_mon']=o.mon.map(SDM).astype(float)
o['p_sp']=ndtr(o.mkt/o.sd_mon); o['p_spf']=ndtr(o.mkt/o.sd_margin)
o['p_M0']=o.p_home_win; o['p_M0n']=ndtr(o.mean_margin/o.sd_margin)
res={'meta':{'n':len(o),'by_season':o.season.value_counts().sort_index().to_dict(),
  'n_by_season_phase':{f'{s}_{p}':int(n) for (s,p),n in o.groupby(['season','ph']).size().items()},
  'spread_cov':{str(s):float(g.hasS.mean()) for s,g in o.groupby('season')},
  'spread_cov_by_phase':{f'{s}_{p}':float(g.hasS.mean()) for (s,p),g in o.groupby(['season','ph'])},
  'ml_valid':int(o.hasM.sum()),'both_spread_ml':int((o.hasS&o.hasM).sum()),
  'corr_mean_margin_vs_minus_spread':float(np.corrcoef(o.mean_margin[o.hasS],o.mkt[o.hasS])[0,1])}}

# ---------------- fitting ----------------
W=np.arange(0,1.0005,0.001)
def fit_w(x,target='mkt'):
    m=x.mean_margin.values[:,None]; tgt=x[target].values[:,None]; sd=x.sd_margin.values[:,None]; y=x.y.values[:,None]
    mp=m+W[None,:]*(tgt-m); p=ndtr(mp/sd); L=ll(y,p).mean(0)
    return float(W[int(np.argmin(L))])
def fit_mse(x):
    a=(x.mkt-x.mean_margin).values; b=(x.margin-x.mean_margin).values
    return float(np.clip((a*b).sum()/(a*a).sum(),0,1))
WG=np.arange(0,1.001,0.01); KG=np.arange(0.70,1.3001,0.02)
def fit_wk(x):
    m=x.mean_margin.values; mk=x.mkt.values; sd=x.sd_margin.values; y=x.y.values
    best=(9e9,0,1)
    for w in WG:
        mp=m+w*(mk-m)
        for k in KG:
            L=ll(y,ndtr(mp/(k*sd))).mean()
            if L<best[0]-1e-15: best=(L,float(w),float(k))
    return best[1],best[2]
folds={}
for s in (2025,2026):
    tr=o[(o.season!=s)]; f={}
    trS=tr[tr.hasS]; f['g']=fit_w(trS)
    for ph in ('ND','JM'):
        x=trS[trS.ph==ph]; f['w_'+ph]=fit_w(x); f['mse_'+ph]=fit_mse(x); f['wk_'+ph]=fit_wk(x)
        xm=tr[tr.hasM&(tr.ph==ph)]; f['ml_'+ph]=fit_w(xm,'m_ml')
    f['mse_g']=fit_mse(trS); f['train_season']=int(tr.season.iloc[0])
    folds[s]=f
res['fits']={str(s):{k:(list(v) if isinstance(v,tuple) else v) for k,v in f.items()} for s,f in folds.items()}

# ---------------- arms ----------------
def arm_p(df,wcol,kcol=None,target='mkt',has='hasS'):
    m=df.mean_margin.values; tg=df[target].values; w=df[wcol].values
    k=1.0 if kcol is None else df[kcol].values
    mp=np.where(df[has].values,m+w*(tg-m),m)
    p=ndtr(mp/(k*df.sd_margin.values))
    return np.where(df[has].values,p,df.p_M0.values), mp
def setw(name,fn):
    o[name]=[fn(folds[s],ph) for s,ph in zip(o.season,o.ph)]
setw('w_g',lambda f,ph: f['g'])
setw('w_p',lambda f,ph: f['w_'+ph] if ph in('ND','JM') else f['g'])
setw('w_mse',lambda f,ph: f['mse_'+ph] if ph in('ND','JM') else f['mse_g'])
setw('w_k',lambda f,ph: f['wk_'+ph][0] if ph in('ND','JM') else f['g'])
setw('k_k',lambda f,ph: f['wk_'+ph][1] if ph in('ND','JM') else 1.0)
setw('w_ml',lambda f,ph: f['ml_'+ph] if ph in('ND','JM') else 0.0)
o['p_Sg'],o['m_Sg']=arm_p(o,'w_g'); o['p_Sp'],o['m_Sp']=arm_p(o,'w_p')
o['p_Spmse'],o['m_Spmse']=arm_p(o,'w_mse'); o['p_Spsd'],_=arm_p(o,'w_k','k_k')
o['p_Sml'],_=arm_p(o,'w_ml',target='m_ml',has='hasM')
ARMS=['M0','M0n','Sg','Sp','Spmse','Spsd','Sml']
res['meta']['max_abs_M0_vs_M0n']=float(np.abs(o.p_M0-o.p_M0n).max())
for a in ARMS+['pow','sp','spf']:
    p=o['p_'+a] if a in ARMS else o['p_'+a]
    o['ll_'+a]=ll(o.y,p); o['br_'+a]=(p-o.y)**2
# margin errors
o['se_M0']=(o.margin-o.mean_margin)**2; o['se_mkt']=(o.margin-o.mkt)**2
o['se_Sg']=(o.margin-o.m_Sg)**2; o['se_Sp']=(o.margin-o.m_Sp)**2; o['se_Spmse']=(o.margin-o.m_Spmse)**2
# diffs: positive = alternative better
for a in ('Sg','Sp','Spmse','Spsd','Sml','M0n'):
    o['dll_'+a]=o.ll_M0-o['ll_'+a]; o['dbr_'+a]=o.br_M0-o['br_'+a]
o['dll_SgSp']=o.ll_Sg-o.ll_Sp; o['dbr_SgSp']=o.br_Sg-o.br_Sp
o['dll_SpSpsd']=o.ll_Sp-o.ll_Spsd
for a in ('Sp','Sg','M0','Spsd'):
    o['dllc_pow_'+a]=o['ll_'+a]-o.ll_pow       # >0 means market power close better than arm
    o['dbrc_pow_'+a]=o['br_'+a]-o.br_pow
o['dll_Sp_sp']=o.ll_sp-o.ll_Sp
# favorites (M0-defined)
fh=o.p_M0>=0.5; pf=np.where(fh,o.p_M0,1-o.p_M0); o['isfav']=pf>=0.75
o['yf']=np.where(fh,o.y,1-o.y)
for a in ARMS+['pow','sp']:
    o['pf_'+a]=np.where(fh,o['p_'+a],1-o['p_'+a]); o['gap_'+a]=o.yf-o['pf_'+a]
# own-favorite gaps (arm-defined)
for a in ('M0','Sg','Sp'):
    pfa=np.where(o['p_'+a]>=0.5,o['p_'+a],1-o['p_'+a]); yfa=np.where(o['p_'+a]>=0.5,o.y,1-o.y)
    o['own_'+a]=(pfa>=0.75).astype(float); o['owngap_'+a]=np.where(pfa>=0.75,yfa-pfa,0.0)

def boot(df,cols,gen,ratio=None):
    n=len(df)
    if n==0: return {'n':0}
    g=df.groupby('pdate'); cnt=g.size().values.astype(float); sums={c:g[c].sum().values for c in cols}
    nd=len(cnt); idx=gen.integers(0,nd,(B,nd)); N=cnt[idx].sum(1)
    out={'n':int(n),'n_dates':int(nd)}
    for c in cols:
        b=sums[c][idx].sum(1)/N; out[c]=[float(df[c].mean()),float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
    return out
GROUPS=[(ph,s) for ph in ('ND','JM','ALL') for s in (2025,2026,'pooled')]
def sel(df,ph,s):
    x=df
    if ph!='ALL': x=x[x.ph==ph]
    if s!='pooled': x=x[x.season==s]
    return x
cols_all=['ll_M0','ll_M0n','ll_Sg','ll_Sp','ll_Spmse','ll_Spsd','ll_Sml','br_M0','br_Sg','br_Sp','dll_Sg','dll_Sp','dll_Spmse','dll_Spsd','dll_Sml','dll_M0n','dll_SgSp','dll_SpSpsd','dbr_Sg','dbr_Sp','dbr_SgSp']
res['ALLgames']={f'{ph}_{s}':boot(sel(o,ph,s),cols_all,rng) for ph,s in GROUPS}
# V set margin errors
V=o[o.hasS]
res['V_margin']={}
for ph,s in GROUPS:
    r=boot(sel(V,ph,s),['se_M0','se_mkt','se_Sg','se_Sp','se_Spmse'],rng)
    res['V_margin'][f'{ph}_{s}']={k:([float(np.sqrt(max(x,0))) for x in v] if isinstance(v,list) else v) for k,v in r.items()}
# C set market comparison
C=o[o.hasS&o.hasM]
cc=['ll_M0','ll_Sp','ll_Sg','ll_pow','ll_sp','br_M0','br_Sp','br_pow','dllc_pow_M0','dllc_pow_Sp','dllc_pow_Sg','dllc_pow_Spsd','dbrc_pow_M0','dbrc_pow_Sp','dll_Sp','dll_Sp_sp']
res['Cset']={f'{ph}_{s}':boot(sel(C,ph,s),cc,rng) for ph,s in GROUPS}
# favorites
Fv=o[o.isfav]
fc=['yf']+['pf_'+a for a in ('M0','Sg','Sp','Spmse','Spsd')]+['gap_'+a for a in ('M0','Sg','Sp','Spmse','Spsd')]
res['Fav']={f'{ph}_{s}':boot(sel(Fv,ph,s),fc,rng) for ph,s in GROUPS}
Fc=Fv[Fv.hasS&Fv.hasM]
fcc=['yf','pf_M0','pf_Sp','pf_Sg','pf_pow','gap_M0','gap_Sp','gap_Sg','gap_pow']
res['FavC']={f'{ph}_{s}':boot(sel(Fc,ph,s),fcc,rng) for ph,s in GROUPS}
# own-favorite robustness: n and gaps (mean over own-fav games = sum/ n)
res['OwnFav']={}
for ph,s in GROUPS:
    x=sel(o,ph,s); r={}
    for a in ('M0','Sg','Sp'):
        nn=int(x['own_'+a].sum()); r[a]={'n':nn,'gap':float(x['owngap_'+a].sum()/nn) if nn else None}
    res['OwnFav'][f'{ph}_{s}']=r
# ---------------- verdict ----------------
A=res['ALLgames']
R1={s:A[f'ALL_{s}']['dll_Sp'][0] for s in (2025,2026)}
R2=A['ALL_pooled']['dll_Sp'][1]
R3={s:A[f'JM_{s}']['dll_SgSp'][0] for s in (2025,2026)}
R4={s:{'M0':res['Fav'][f'JM_{s}']['gap_M0'][0],'Sp':res['Fav'][f'JM_{s}']['gap_Sp'][0]} for s in (2025,2026)}
R5={s:A[f'ND_{s}']['dll_Sp'][0] for s in (2025,2026)}
ok1=all(v>=0.001 for v in R1.values()); ok2=R2>0; ok3=all(v>0 for v in R3.values())
ok4=all(abs(v['Sp'])<abs(v['M0']) for v in R4.values()); ok5=all(v>=-0.001 for v in R5.values())
res['verdict']={'R1_gain_all_by_season':R1,'R1':ok1,'R2_pooled_CI_lo':R2,'R2':ok2,'R3_JM_Sg_minus_Sp':R3,'R3':ok3,'R4_JM_gap':R4,'R4':ok4,'R5_ND_gain':R5,'R5':ok5,
  'KEEP':bool(ok1 and ok2 and ok3 and ok4 and ok5)}

# ---------------- 2027 descriptive ----------------
fz={'w_ND':np.mean([folds[s]['w_ND'] for s in folds]),'w_JM':np.mean([folds[s]['w_JM'] for s in folds]),'w_g':np.mean([folds[s]['g'] for s in folds])}
res['frozen']=fz
fr=pd.read_json('research/cbb_track_2026-11-30/shadow/forecasts.jsonl',lines=True)
fr=fr[(fr.record_type=='forecast')&(fr.dry_run==False)].copy()
fr['obs']=pd.to_datetime(fr.observed_at,utc=True); fr['st']=pd.to_datetime(fr.start_utc,utc=True)
n_rows=len(fr)
fr=fr[(fr.pacific_date>='2026-12-01')&(fr.pacific_date<='2026-12-09')&(fr.obs<fr.st)]
fr=fr.sort_values(['obs']).drop_duplicates('game_id',keep='last')
fr['game_id']=fr.game_id.astype(np.int64)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[(g.season==2027)&(g.final==True)][['game_id','home_score','away_score']].copy(); g['game_id']=g.game_id.astype(np.int64)
s27=fr.merge(g,on='game_id',how='inner')
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); cl=cl[cl.season==2027].copy(); cl['game_id']=cl.game_id.astype(np.int64)
sp=cl.dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id')[['game_id','home_spread']]
ml=cl.dropna(subset=['home_ml','away_ml']).sort_values('priority').drop_duplicates('game_id')[['game_id','home_ml','away_ml']]
s27=s27.merge(sp,on='game_id',how='left').merge(ml,on='game_id',how='left')
s27['y']=(s27.home_score>s27.away_score).astype(float); s27['margin']=s27.home_score-s27.away_score
s27['mkt']=-s27.home_spread; s27['hasS']=s27.mkt.notna(); s27['p_pow']=power_p(s27.home_ml.values,s27.away_ml.values)
s27['pdate']=s27.pacific_date.astype(str); s27['w_ND']=fz['w_ND']; s27['w_g']=fz['w_g']
s27['p_M0']=s27.p_home_win
s27['p_Sg'],_=arm_p(s27,'w_g'); s27['p_Sp'],_=arm_p(s27,'w_ND')
for a in ('M0','Sg','Sp'): s27['ll_'+a]=ll(s27.y,s27['p_'+a]); s27['br_'+a]=(s27['p_'+a]-s27.y)**2
s27['hasM']=s27.p_pow.notna()
s27['ll_pow']=ll(s27.y,s27.p_pow); s27['br_pow']=(s27.p_pow-s27.y)**2
s27['dll_Sp']=s27.ll_M0-s27.ll_Sp; s27['dll_Sg']=s27.ll_M0-s27.ll_Sg; s27['dll_SgSp']=s27.ll_Sg-s27.ll_Sp
s27['dbr_Sp']=s27.br_M0-s27.br_Sp
fh=s27.p_M0>=0.5; s27['pf']=np.where(fh,s27.p_M0,1-s27.p_M0); s27['isfav']=s27.pf>=0.75; s27['yf']=np.where(fh,s27.y,1-s27.y)
for a in ('M0','Sg','Sp','pow'):
    s27['pf_'+a]=np.where(fh,s27['p_'+a],1-s27['p_'+a]); s27['gap_'+a]=s27.yf-s27['pf_'+a]
res['S27']={'meta':{'nondry_rows_total':n_rows,'games_forecast_pretip_dec1_9':int(len(fr)),'games_final_joined':int(len(s27)),'with_spread':int(s27.hasS.sum()),'with_valid_ml':int(s27.hasM.sum()),'fav_n':int(s27.isfav.sum()),'fav_with_spread':int((s27.isfav&s27.hasS).sum()),'dates':int(s27.pdate.nunique())}}
res['S27']['all']=boot(s27,['ll_M0','ll_Sg','ll_Sp','br_M0','br_Sg','br_Sp','dll_Sp','dll_Sg','dll_SgSp','dbr_Sp'],rng)
res['S27']['V']=boot(s27[s27.hasS],['ll_M0','ll_Sp','dll_Sp','dll_Sg','dll_SgSp'],rng)
res['S27']['C']=boot(s27[s27.hasS&s27.hasM],['ll_M0','ll_Sp','ll_pow','br_M0','br_Sp','br_pow'],rng)
f27=s27[s27.isfav]
res['S27']['fav']=boot(f27,['yf','pf_M0','pf_Sg','pf_Sp','gap_M0','gap_Sg','gap_Sp'],rng)
res['S27']['fav_spread']=boot(f27[f27.hasS],['yf','pf_M0','pf_Sg','pf_Sp','gap_M0','gap_Sg','gap_Sp'],rng)
res['S27']['fav_C']=boot(f27[f27.hasS&f27.hasM],['yf','pf_M0','pf_Sp','pf_pow','gap_M0','gap_Sp','gap_pow'],rng)
json.dump(res,open(D+'results.json','w'),indent=1,default=float)
print(json.dumps(res['fits'],indent=1)); print(json.dumps(res['verdict'],indent=1)); print(json.dumps(res['meta'],indent=1))
