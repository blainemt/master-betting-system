# MR-52 run.py: see PREREG.md. Read-only on data/. Prints and writes results.json.
import json, hashlib, sys
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
D='research/model_continuous/mr52_cbb_fav_ml_reliability_2026-12-10/'
B=2000; rng=np.random.default_rng(20261210)
SD={11:11.55,12:11.55,1:11.01,2:11.01,3:10.9,4:10.9}
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()[:16]
CL=lambda p: np.clip(p,1e-6,1-1e-6)
def ll(y,p): p=CL(p); return -(y*np.log(p)+(1-y)*np.log(1-p))

# ---------- load ----------
o=pd.read_parquet('data/cbb/oos_predictions.parquet')
o=o[['game_id','season','start_utc','p_home_win','mean_margin','sd_margin','home_score','away_score']].copy()
o['game_id']=o.game_id.astype(str)
t=o.start_utc.dt.tz_convert('America/Los_Angeles'); o['pdate']=t.dt.strftime('%Y-%m-%d'); o['mon']=t.dt.month
o['phase']=np.where(o.mon.isin([11,12]),'ND',np.where(o.mon.isin([1,2,3]),'JM','OTHER'))
o['margin']=o.home_score-o.away_score; o['hw']=(o.margin>0).astype(float)
assert (o.margin!=0).all()
cl=pd.read_parquet('data/cbb/closing_lines.parquet'); cl['game_id']=cl.game_id.astype(str)

def power_close(cl):
    m=cl.dropna(subset=['home_ml','away_ml']).sort_values('priority').drop_duplicates('game_id').copy()
    imp=lambda x: np.where(x<0,-x/(-x+100),100/(x+100))
    ok=(m.home_ml.abs()>=100)&(m.away_ml.abs()>=100)
    ph,pa=imp(m.home_ml.values),imp(m.away_ml.values); ov=ph+pa
    ok=ok&(ov>=0.99)&(ov<=1.25)
    k=np.full(len(m),np.nan); ppow=np.full(len(m),np.nan)
    for i in np.where(ok)[0]:
        f=lambda kk: ph[i]**kk+pa[i]**kk-1
        kk=brentq(f,0.1,5.0); k[i]=kk; ppow[i]=ph[i]**kk
    m['p_pow_home']=ppow; m['ml_ok']=ok; m['overround']=ov
    return m[['game_id','p_pow_home','ml_ok','overround']]
def close_spread(cl):
    s=cl.dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id')
    return s[['game_id','home_spread']].rename(columns={'home_spread':'cspread'})
pw=power_close(cl); sp=close_spread(cl)
ml_all=cl.dropna(subset=['home_ml','away_ml']).game_id.nunique()
o=o.merge(pw,on='game_id',how='left').merge(sp,on='game_id',how='left')

# ---------- LOSO fitted sd (a2) ----------
def pgrp(m): return np.where(m.isin([11,12]),'ND',np.where(m.isin([1,2]),'JF','MA'))
o['pg']=pgrp(o.mon)
fit={}
for s in (2025,2026):
    for g in ('ND','JF','MA'):
        x=o[(o.season!=s)&(o.pg==g)]; fit[(s,g)]=float(np.sqrt(np.mean((x.margin-x.mean_margin)**2)))
o['sd_a']=o.mon.map(SD).astype(float)
o['sd_a2']=[fit[(s,g)] for s,g in zip(o.season,o.pg)]
# home-side probabilities
o['pm_h']=o.p_home_win
o['pa_h']=norm.cdf(o.mean_margin/o.sd_a)
o['pa2_h']=norm.cdf(o.mean_margin/o.sd_a2)
o['pap_h']=norm.cdf(-o.cspread/o.sd_a)     # closing spread benchmark
o['pb_h']=o.p_pow_home
o['valid']=o.ml_ok.fillna(False).astype(bool)&o.cspread.notna()
# favorite side by model
o['favhome']=o.pm_h>=0.5
o['pf']=np.where(o.favhome,o.pm_h,1-o.pm_h)
o['isfav']=o.pf>=0.75
def fs(c): return np.where(o.favhome,o[c],1-o[c])
o['y']=np.where(o.favhome,o.hw,1-o.hw)
for k in ('m','a','a2','ap','b'): o['p_'+k]=fs('p'+k+'_h')
o['band']=pd.cut(o.pf,[0.75,0.85,0.92,1.0001],right=False,labels=['0.75-0.85','0.85-0.92','0.92+']).astype(object)

# ---------- bootstrap summarizer ----------
def boot(df,cols,seedgen):
    """date-clustered bootstrap of column means; returns {col:(est,lo,hi)} and n,ndates"""
    n=len(df)
    if n==0: return {'n':0}
    g=df.groupby('pdate'); cnt=g.size().values.astype(float); sums={c:g[c].sum().values for c in cols}
    nd=len(cnt); idx=seedgen.integers(0,nd,(B,nd)); N=cnt[idx].sum(1)
    out={'n':int(n),'n_dates':int(nd)}
    for c in cols:
        est=float(df[c].mean()); b=sums[c][idx].sum(1)/N
        out[c]=[est,float(np.percentile(b,2.5)),float(np.percentile(b,97.5))]
    return out

res={'meta':{}}
res['meta']['inputs']={'oos_rows':len(o),'oos_sha16':sha('data/cbb/oos_predictions.parquet'),'closing_sha16':sha('data/cbb/closing_lines.parquet'),
 'games_sha16':sha('data/cbb/games.parquet'),'oos_by_season':o.season.value_counts().sort_index().to_dict(),
 'oos_by_phase_season':{f'{s}_{p}':int(n) for (s,p),n in o.groupby(['season','phase']).size().items()},
 'games_with_valid_power_close':int(o.valid.sum()),'oos_with_ml_row':int(o.p_pow_home.notna().sum()),'oos_ml_dropped_by_overround_filter':int((o.ml_ok==False).sum()),
 'oos_with_closing_spread':int(o.cspread.notna().sum()),'loso_sd_fit':{f'{k[0]}_{k[1]}':v for k,v in fit.items()},
 'model_p_vs_Phi_maxdiff':float(np.abs(norm.cdf(o.mean_margin/o.sd_margin)-o.p_home_win).max())}
# model sd diag
res['meta']['sd_margin_by_phase_season']={f'{s}_{p}':float(v) for (s,p),v in o.groupby(['season','phase']).sd_margin.mean().items()}

# derived columns for bootstrap (fav side)
def add(df):
    df=df.copy()
    df['hit']=df.y
    for k in ('m','a','a2','ap','b'):
        df['ll_'+k]=ll(df.y,df['p_'+k])
    for k in ('a','a2','ap','b'):
        df['dll_'+k]=df.ll_m-df['ll_'+k]       # positive = alt better than model
    df['dll_a_vs_b']=df.ll_a-df.ll_b
    for k in ('m','a','a2','ap','b'): df['hmp_'+k]=df.y-df['p_'+k]
    return df
FC=['hit','p_m','p_a','p_a2','p_ap','p_b','hmp_m','hmp_a','hmp_a2','hmp_ap','hmp_b','ll_m','ll_a','ll_a2','ll_ap','ll_b','dll_a','dll_a2','dll_ap','dll_b','dll_a_vs_b']

# ---------- Decision set D (model favorites, Nov-Dec; no close needed) ----------
Dset=o[o.isfav].copy(); Dset['hit']=Dset.y; Dset['p_m_']=Dset.p_m; Dset['hmp_m']=Dset.y-Dset.p_m
DC=['hit','p_m','hmp_m']
res['D']={}
order=[('ND','pooled'),('ND',2025),('ND',2026),('JM','pooled'),('JM',2025),('JM',2026),('ALL','pooled'),('ALL',2025),('ALL',2026)]
def sel(df,ph,s):
    x=df
    if ph!='ALL': x=x[x.phase==ph]
    if s!='pooled': x=x[x.season==s]
    return x
for ph,s in order:
    x=sel(Dset,ph,s); res['D'][f'{ph}_{s}']=boot(x,DC,rng)
    for b in ['0.75-0.85','0.85-0.92','0.92+']:
        res['D'][f'{ph}_{s}_band_{b}']=boot(x[x.band==b],DC,rng)

# ---------- Set F (fav-side, complete case) ----------
F=add(o[o.isfav&o.valid])
res['F']={}
for ph,s in order:
    x=sel(F,ph,s); res['F'][f'{ph}_{s}']=boot(x,FC,rng)
    for b in ['0.75-0.85','0.85-0.92','0.92+']:
        res['F'][f'{ph}_{s}_band_{b}']=boot(x[x.band==b],FC,rng)

# ---------- Set A (all games, home outcome) ----------
A=o[o.valid].copy(); A['y']=A.hw
for k in ('m','a','a2','ap','b'): A['ll_'+k]=ll(A.y,A['p'+k+'_h']); A['p_'+k]=A['p'+k+'_h']
for k in ('a','a2','ap','b'): A['dll_'+k]=A.ll_m-A['ll_'+k]
A['hit']=A.y
AC=['hit','p_m','p_a','p_ap','p_b','ll_m','ll_a','ll_a2','ll_ap','ll_b','dll_a','dll_a2','dll_ap','dll_b']
res['A']={}
for ph,s in order: res['A'][f'{ph}_{s}']=boot(sel(A,ph,s),AC,rng)

# ---------- 2027 shadow ----------
rows=[json.loads(l) for l in open('research/cbb_track_2026-11-30/shadow/forecasts.jsonl')]
sh=pd.DataFrame(rows); sh=sh[sh.record_type=='forecast']
sh['obs']=pd.to_datetime(sh.observed_at,utc=True); sh['st']=pd.to_datetime(sh.start_utc,utc=True)
n_all=len(sh); sh=sh[(sh.obs<sh.st)&(sh.pacific_date>='2026-12-01')]
sh=sh.sort_values('obs').drop_duplicates('game_id',keep='last'); sh['game_id']=sh.game_id.astype(str)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[(g.final==True)&(g.season==2027)].copy(); g['game_id']=g.game_id.astype(str)
g['hw']=(g.home_score>g.away_score).astype(float)
s27=sh.merge(g[['game_id','hw','start_utc']].rename(columns={'start_utc':'g_start'}),on='game_id',how='inner')
s27=s27.merge(pw,on='game_id',how='left').merge(sp,on='game_id',how='left')   # closing lines include 2027
s27['pdate']=s27.pacific_date
s27['favhome']=s27.p_home_win>=0.5; s27['pf']=np.where(s27.favhome,s27.p_home_win,1-s27.p_home_win)
s27=s27[s27.pf>=0.75].copy()
s27['y']=np.where(s27.favhome,s27.hw,1-s27.hw)
s27['p_m']=s27.pf
s27['p_a']=norm.cdf(np.where(s27.favhome,1,-1)*s27.mean_margin/11.55)
s27['p_b']=np.where(s27.favhome,s27.p_pow_home,1-s27.p_pow_home)
s27['p_ap']=norm.cdf(np.where(s27.favhome,-1,1)*s27.cspread/11.55)
s27['p_a2']=s27.p_a
s27['valid']=s27.ml_ok.fillna(False).astype(bool)&s27.cspread.notna()
s27['band']=pd.cut(s27.pf,[0.75,0.85,0.92,1.0001],right=False,labels=['0.75-0.85','0.85-0.92','0.92+']).astype(object)
S=add(s27)
res['S27']={'meta':{'shadow_records_total':n_all,'latest_pretip_per_game_finals_joined_all_fav_or_not':int(len(sh.merge(g[['game_id']],on='game_id'))),
  'max_start_included':str(g[g.game_id.isin(s27.game_id)].start_utc.max()),'n_fav_with_valid_close':int(S.valid.sum())}}
res['S27']['all_fav']=boot(S,['hit','p_m','hmp_m','p_a','hmp_a','ll_m','ll_a'],rng)
Sv=S[S.valid]; res['S27']['fav_valid_close']=boot(Sv,FC,rng)
for b in ['0.75-0.85','0.85-0.92','0.92+']:
    res['S27']['band_'+b]=boot(S[S.band==b],['hit','p_m','hmp_m','p_a','hmp_a'],rng)
    res['S27']['band_'+b+'_valid']=boot(Sv[Sv.band==b],FC,rng)
# calibrated-but-no-close games count
# ---------- verdicts ----------
d=res['D']['ND_pooled']; hm=d['hmp_m']
real=(hm[0]<=-0.03) and (hm[2]<0)
f25=res['F']['ND_2025']; # switch uses all-phase per season on F
sw={}
for s in (2025,2026):
    sw[s]=res['F'][f'ALL_{s}']['dll_a']
switch=all(v[0]>=0.002 for v in sw.values())
res['verdicts']={'IDEA346_overconfidence_REAL':bool(real),'ND_pooled_hit_minus_model_p':hm,
 'SWITCH_to_spread_implied':bool(switch),'dll_a_by_season_allphase_setF':{str(k):v for k,v in sw.items()},
 'dll_a_ND_by_season':{str(s):res['F'][f'ND_{s}']['dll_a'] for s in (2025,2026)},
 'dll_a_JM_by_season':{str(s):res['F'][f'JM_{s}']['dll_a'] for s in (2025,2026)}}
# ---------- NBA V-346a ----------
c=pd.read_parquet('research/gamelines_rebuild_2026_11_04/nba_walkforward_contracts.parquet')
c=c[(c.market=='ML')&(c.eligible_oos)&(c.season.isin([2024,2025]))].copy()
gm=pd.read_parquet('research/gamelines_rebuild_2026_11_04/nba_walkforward_games.parquet',columns=['gid','date'])
c['gid']=c.gid.astype(str); gm['gid']=gm.gid.astype(str)
c=c.merge(gm,on='gid',suffixes=('','_g'))
c['mon']=pd.to_datetime(c.date_g).dt.month
c['y']=(c.outcome.astype(str)=='win').astype(float)
c['pdate']=c.date_g.astype(str)
nb=c[c.p>=0.75].copy(); nb['phase']=np.where(nb.mon.isin([10,11,12]),'OctDec','JanApr'); nb['hit']=nb.y; nb['hmp']=nb.y-nb.p
nb['p_m']=nb.p; 
res['NBA']={'outcome_values':sorted(map(str,c.outcome.unique()))}
for ph in ('OctDec','JanApr','ALL'):
    for s in ('pooled',2024,2025):
        x=nb
        if ph!='ALL': x=x[x.phase==ph]
        if s!='pooled': x=x[x.season==s]
        res['NBA'][f'{ph}_{s}']=boot(x,['hit','p_m','hmp'],rng)
json.dump(res,open(D+'results.json','w'),indent=1,default=float)
print(json.dumps(res['verdicts'],indent=1)); print(json.dumps(res['meta'],indent=1)[:3000])
