import json, math, time, warnings
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from scipy.special import logit, expit, ndtr, ndtri
from scipy.stats import multivariate_t, t as tdist, norm
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
import lightgbm as lgb

warnings.filterwarnings('ignore')
SEED=20261230
WORK=Path('/workspace/master-betting/research/freebuff_runs/fbq_ac1230_3_work')
OUT_MD=Path('/workspace/master-betting/research/freebuff_runs/fbq_ac1230_3_miss_hazard_diversification.md')
OUT_JSON=OUT_MD.with_suffix('.json')
FBQ966=Path('/workspace/master-betting/research/freebuff_runs/fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json')
H_REAL=float(json.loads(FBQ966.read_text())['tax']['overall']['median_h_gross'])
FEE_PCT=0.07
rng=np.random.default_rng(SEED)

# -------- utilities --------
def fee_rule(p):
    p=min(max(float(p),0.0),1.0)
    return math.ceil(FEE_PCT*p*(1.0-p)*100.0-1e-12)/100.0

def brier(y,p):
    y=np.asarray(y,float); p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return float(np.mean((y-p)**2))
def logloss(y,p):
    y=np.asarray(y,float); p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))

# Gauss-Legendre bivariate normal CDF (same method as parlay_lab.dependence)
NGL,WGL=np.polynomial.legendre.leggauss(20)
def bvnorm(p,q,rho):
    p=np.clip(np.asarray(p,float),1e-8,1-1e-8); q=np.clip(np.asarray(q,float),1e-8,1-1e-8)
    a=ndtri(p); b=ndtri(q); out=p*q
    rho=np.clip(np.asarray(rho,float),-0.98,0.98)
    for n,w in zip(NGL,WGL):
        r=rho*(n+1.0)/2.0
        v=np.maximum(1.0-r*r,1e-10)
        out=out + w*rho/2.0*np.exp(-(a*a-2*r*a*b+b*b)/(2*v))/(2*np.pi*np.sqrt(v))
    return np.clip(out,1e-12,1.0)

def t_joint(p,q,rho,df=5):
    p=float(np.clip(p,1e-6,1-1e-6)); q=float(np.clip(q,1e-6,1-1e-6)); rho=float(np.clip(rho,-0.9,0.9))
    x=[float(tdist.ppf(p,df)),float(tdist.ppf(q,df))]
    return float(multivariate_t.cdf(x,loc=[0,0],shape=[[1,rho],[rho,1]],df=df))

def boot_dates_date_metric(dates, vals, B=2000):
    """Bootstrap mean of row-level values clustered by date. vals can be signed."""
    df=pd.DataFrame({'d':np.asarray(dates),'v':np.asarray(vals,float)})
    g=df.groupby('d',sort=True)['v'].agg(['sum','count']).to_numpy()
    if len(g)==0: return {'mean':None,'ci':[None,None],'p':None,'n_dates':0}
    sums=g[:,0]; cnt=g[:,1]; rngl=np.random.default_rng(SEED)
    idx=rngl.integers(len(g),size=(B,len(g)))
    means=sums[idx].sum(axis=1)/cnt[idx].sum(axis=1)
    obs=float(sums.sum()/cnt.sum())
    lo,hi=np.percentile(means,[2.5,97.5]).tolist()
    p=2.0*min(float(np.mean(means<=0)),float(np.mean(means>=0)))
    return {'mean':obs,'ci':[lo,hi],'p':min(1.0,float(p)),'n_dates':len(g)}

def boot_dates_ratio(dates, profit, cost, B=2000):
    df=pd.DataFrame({'d':np.asarray(dates),'p':np.asarray(profit,float),'c':np.asarray(cost,float)})
    g=df.groupby('d',sort=True)[['p','c']].sum().to_numpy()
    if len(g)==0: return {'mean':None,'ci':[None,None],'p':None,'n_dates':0}
    rngl=np.random.default_rng(SEED+7); idx=rngl.integers(len(g),size=(B,len(g)))
    ps=g[:,0][idx].sum(axis=1); cs=g[:,1][idx].sum(axis=1)
    rois=ps/cs; obs=float(g[:,0].sum()/g[:,1].sum())
    lo,hi=np.percentile(rois,[2.5,97.5]).tolist()
    p=2.0*min(float(np.mean(rois<=0)),float(np.mean(rois>=0)))
    return {'mean':obs,'ci':[lo,hi],'p':min(1.0,float(p)),'n_dates':len(g)}

def boot_diff_flag_resid(dates, flag, resid, B=2000):
    df=pd.DataFrame({'d':np.asarray(dates),'f':np.asarray(flag,bool),'r':np.asarray(resid,float)})
    # enough sums per date for flag and rest
    tab=df.groupby('d').apply(lambda x: pd.Series({'sf':x.loc[x['f'],'r'].sum(),'nf':x['f'].sum(),'sr':x.loc[~x['f'],'r'].sum(),'nr':(~x['f']).sum()})).to_numpy()
    if len(tab)==0: return {'diff':None,'ci':[None,None],'p':None}
    rngl=np.random.default_rng(SEED+11); idx=rngl.integers(len(tab),size=(B,len(tab)))
    sf=tab[:,0][idx].sum(axis=1); nf=tab[:,1][idx].sum(axis=1)
    sr=tab[:,2][idx].sum(axis=1); nr=tab[:,3][idx].sum(axis=1)
    diff=np.where((nf>0)&(nr>0), sf/np.maximum(nf,1)-sr/np.maximum(nr,1), np.nan)
    obs=float(tab[:,0].sum()/max(tab[:,1].sum(),1) - tab[:,2].sum()/max(tab[:,3].sum(),1)) if tab[:,1].sum()>0 and tab[:,3].sum()>0 else None
    ok=~np.isnan(diff); dd=diff[ok]
    if len(dd)==0: return {'diff':obs,'ci':[None,None],'p':None}
    lo,hi=np.percentile(dd,[2.5,97.5]).tolist()
    p=2.0*min(float(np.mean(dd<=0)),float(np.mean(dd>=0)))
    return {'diff':obs,'ci':[lo,hi],'p':min(1.0,float(p))}

def fmt(x,nd=4):
    if x is None: return 'NA'
    try:
        if isinstance(x,(float,np.floating)):
            if not np.isfinite(x): return 'NA'
            return f'{x:.{nd}f}'
        return str(x)
    except Exception: return str(x)

# -------- load --------
t0=time.time()
prior=pd.read_parquet(WORK/'prior_legs.parquet')
dec=pd.read_parquet(WORK/'dec_legs.parquet')
print('loaded',len(prior),len(dec),'H_REAL',H_REAL)
# ensure indexes
prior=prior.reset_index(drop=True); dec=dec.reset_index(drop=True)

def norm_player(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return ''
    s=str(s).strip().lower()
    return ' '.join(s.split())

prior['player_key']=prior['player'].map(norm_player) if 'player' in prior.columns else ''
dec['player_key']=dec['player'].map(norm_player)

# -------- features --------
SPORT_CATS=sorted(set(prior['sport'].astype(str)).union(set(dec['sport'].astype(str))))
prior['_sm']=prior['sport'].astype(str)+'|'+prior['market'].astype(str)
dec['_sm']=dec['sport'].astype(str)+'|'+dec['market'].astype(str)
SM_CATS=sorted(set(prior['_sm']).union(set(dec['_sm'])))

def prep_features(df):
    x=pd.DataFrame(index=df.index)
    x['sport']=pd.Categorical(df['sport'].astype(str),categories=SPORT_CATS)
    x['market']=pd.Categorical(df['_sm'].astype(str),categories=SM_CATS)
    x['side']=(df['side'].astype(str).str.lower()=='yes').astype('int8')
    x['line']=pd.to_numeric(df['line'],errors='coerce')
    x['main_flag']=pd.to_numeric(df['main_flag'],errors='coerce')
    mid=pd.to_numeric(df['mid'],errors='coerce').clip(0.005,0.995)
    x['mid']=mid
    x['logit_mid']=logit(mid)
    x['ask']=pd.to_numeric(df['ask'],errors='coerce')
    x['vig']=x['ask']-x['mid']
    x['abs_spread']=pd.to_numeric(df['abs_spread'],errors='coerce')
    x['total_line']=pd.to_numeric(df['total_line'],errors='coerce')
    x['spread_ratio']=x['abs_spread']/x['total_line'].replace(0,np.nan)
    x['is_prop']=df['market'].astype(str).isin(['pts','reb','ast','tpm','player_points','player_shots_on_goal','player_reception_yds','player_receptions','player_rush_yds']).astype('int8')
    return x

def bucket_code(s):
    return pd.to_numeric(s,errors='coerce').fillna(-1).astype('int16')
MARGIN_MAP={'0-3':0,'4-7':1,'8-14':2,'15-24':3,'25+':4}
TOTAL_MAP={'<=-8':0,'-8..-3':1,'-3..3':2,'3..8':3,'>8':4}
def total_bucket_from_surprise(x):
    return np.select([x<=-8,x<=-3,x<=3,x<=8],[0,1,2,3],default=4).astype(float)

def prep_driver_features(df):
    x=prep_features(df)
    ma=pd.to_numeric(df['margin_abs'],errors='coerce')
    ts=pd.to_numeric(df['total_surprise'],errors='coerce')
    x['margin_abs']=ma
    x['margin_cat']=df['margin_bucket'].map(MARGIN_MAP).astype('float')
    x['total_surprise']=ts
    if 'total_bucket' in df.columns:
        x['total_cat']=df['total_bucket'].map(TOTAL_MAP).astype('float')
    else:
        x['total_cat']=pd.Series(total_bucket_from_surprise(ts),index=df.index)
    x['ot_flag']=pd.to_numeric(df['ot_flag'],errors='coerce')
    x['goalie_pull']=pd.to_numeric(df['goalie_pull'],errors='coerce')
    x['starter_short']=pd.to_numeric(df['nba_starter_min_shortfall'],errors='coerce')
    for c in ['margin_abs','margin_cat','total_surprise','total_cat','ot_flag','goalie_pull','starter_short']:
        x[c+'_miss']=x[c].isna().astype('int8')
    return x

xp=prep_features(prior); xd=prep_features(dec)
xpd=prep_driver_features(prior); xdd=prep_driver_features(dec)
FEATS=list(xp.columns)
DFEATS=list(xpd.columns)
DRV_FEATS=['margin_abs','margin_cat','total_surprise','total_cat','ot_flag','goalie_pull','starter_short','margin_abs_miss','margin_cat_miss','total_surprise_miss','total_cat_miss','ot_flag_miss','goalie_pull_miss','starter_short_miss']
yp=prior['hit'].astype(float).to_numpy(); yd=dec['hit'].astype(float).to_numpy()
print('features built',time.time()-t0)

# -------- models and marginals --------
LGB_BASE=dict(n_estimators=250,num_leaves=31,learning_rate=0.05,min_child_samples=500,max_bin=63,n_jobs=1,verbose=-1,random_state=SEED)
def fit_lgb(X,y):
    m=lgb.LGBMClassifier(**LGB_BASE)
    m.fit(X,y,categorical_feature=['sport','market'])
    return m
def pred_lgb(m,X): return np.clip(m.predict_proba(X)[:,1],1e-6,1-1e-6)
def fit_platt(x,y):
    x=np.asarray(x,float).reshape(-1,1)
    lr=LogisticRegression(C=1e6,solver='lbfgs',max_iter=1000)
    lr.fit(x,y)
    return lr
def pred_platt(lr,x): return np.clip(lr.predict_proba(np.asarray(x,float).reshape(-1,1))[:,1],1e-6,1-1e-6)
def fit_stack(Xs,y):
    lr=LogisticRegression(C=1e6,solver='lbfgs',max_iter=1000)
    lr.fit(np.asarray(Xs,float),y)
    return lr
def pred_stack(lr,Xs): return np.clip(lr.predict_proba(np.asarray(Xs,float))[:,1],1e-6,1-1e-6)

# Prior walk-forward folds
prior_wf=pd.DataFrame({'season':prior['season'].astype(str),'date':prior['date'].astype(str),'y':yp})
prior_wf['mid_raw']=xp['mid'].to_numpy()
prior_wf['gbdt_raw']=np.nan; prior_wf['mid_platt']=np.nan; prior_wf['gbdt_platt']=np.nan; prior_wf['stack_platt']=np.nan
prior_wf['tested']=False
seasons=sorted(prior['season'].astype(str).unique())
fold_metrics=[]
for train_s,test_s in [(['2023-24'],'2024-25'),(['2023-24','2024-25'],'2025-26')]:
    tr=prior['season'].astype(str).isin(train_s).to_numpy(); te=(prior['season'].astype(str)==test_s).to_numpy()
    m=fit_lgb(xp[tr],yp[tr])
    pm_tr=fit_platt(xp.loc[tr,'logit_mid'].to_numpy(),yp[tr])
    pg_tr=pred_lgb(m,xp[tr])
    pl_g=fit_platt(logit(pg_tr),yp[tr])
    Xs_tr=np.column_stack([xp.loc[tr,'logit_mid'].to_numpy(),logit(pg_tr)])
    pl_st=fit_stack(Xs_tr,yp[tr])
    pg_te=pred_lgb(m,xp[te])
    prior_wf.loc[te,'gbdt_raw']=pg_te
    prior_wf.loc[te,'mid_platt']=pred_platt(pm_tr,xp.loc[te,'logit_mid'].to_numpy())
    prior_wf.loc[te,'gbdt_platt']=pred_platt(pl_g,logit(pg_te))
    prior_wf.loc[te,'stack_platt']=pred_stack(pl_st,np.column_stack([xp.loc[te,'logit_mid'].to_numpy(),logit(pg_te)]))
    prior_wf.loc[te,'tested']=True
    fold_metrics.append({'test_season':test_s,'n_train':int(tr.sum()),'n_test':int(te.sum()),
        'mid_brier':brier(yp[te],xp.loc[te,'mid']),'gbdt_brier':brier(yp[te],pg_te),
        'mid_logloss':logloss(yp[te],xp.loc[te,'mid']),'gbdt_logloss':logloss(yp[te],pg_te),
        'mid_platt_brier':brier(yp[te],prior_wf.loc[te,'mid_platt']),
        'gbdt_platt_brier':brier(yp[te],prior_wf.loc[te,'gbdt_platt']),
        'stack_platt_brier':brier(yp[te],prior_wf.loc[te,'stack_platt'])})
print('prior wf done',time.time()-t0,fold_metrics)

# Base models trained all prior; LOSO OOS predictions on prior for calibration
base_mid_lr=fit_platt(xp['logit_mid'].to_numpy(),yp)
prior_oos_gbdt=np.full(len(prior),np.nan)
for s in seasons:
    tr=(prior['season'].astype(str)!=s).to_numpy(); te=(prior['season'].astype(str)==s).to_numpy()
    m=fit_lgb(xp[tr],yp[tr]); prior_oos_gbdt[te]=pred_lgb(m,xp[te])
base_gbdt=fit_lgb(xp,yp)
dec['p_gbdt_base']=pred_lgb(base_gbdt,xd)
# driver LOSO + base
prior_oos_drv=np.full(len(prior),np.nan)
for s in seasons:
    tr=(prior['season'].astype(str)!=s).to_numpy(); te=(prior['season'].astype(str)==s).to_numpy()
    m=fit_lgb(xpd[tr],yp[tr]); prior_oos_drv[te]=pred_lgb(m,xpd[te])
base_drv=fit_lgb(xpd,yp)
dec['p_driver_base']=pred_lgb(base_drv,xdd)
print('base+loso done',time.time()-t0)

# Dec rolling calibration strictly using prior + earlier Dec dates
dec['p_mid_raw']=xd['mid'].to_numpy()
dec['p_mid_platt_prior']=pred_platt(base_mid_lr,xd['logit_mid'].to_numpy())
for c in ['p_mid_roll','p_gbdt_raw','p_gbdt_roll','p_stack_roll','p_driver_raw','p_driver_roll']:
    dec[c]=np.nan
dec['p_gbdt_raw']=dec['p_gbdt_base'].to_numpy()
dec['p_driver_raw']=dec['p_driver_base'].to_numpy()
dates_dec=sorted(dec['et_date'].astype(str).unique())
prior_logmid=xp['logit_mid'].to_numpy()
prior_loggbdt=logit(prior_oos_gbdt)
prior_logdrv=logit(prior_oos_drv)
for dt in dates_dec:
    test_mask=(dec['et_date'].astype(str)==dt).to_numpy()
    earlier_mask=(dec['et_date'].astype(str)<dt).to_numpy()
    cal_y=np.concatenate([yp,yd[earlier_mask]])
    cal_logmid=np.concatenate([prior_logmid,xd.loc[earlier_mask,'logit_mid'].to_numpy()])
    cal_loggbdt=np.concatenate([prior_loggbdt,logit(dec.loc[earlier_mask,'p_gbdt_base'].to_numpy())])
    cal_logdrv=np.concatenate([prior_logdrv,logit(dec.loc[earlier_mask,'p_driver_base'].to_numpy())])
    lr_m=fit_platt(cal_logmid,cal_y)
    lr_g=fit_platt(cal_loggbdt,cal_y)
    lr_st=fit_stack(np.column_stack([cal_logmid,cal_loggbdt]),cal_y)
    lr_d=fit_platt(cal_logdrv,cal_y)
    dec.loc[test_mask,'p_mid_roll']=pred_platt(lr_m,xd.loc[test_mask,'logit_mid'].to_numpy())
    dec.loc[test_mask,'p_gbdt_roll']=pred_platt(lr_g,logit(dec.loc[test_mask,'p_gbdt_base'].to_numpy()))
    dec.loc[test_mask,'p_stack_roll']=pred_stack(lr_st,np.column_stack([xd.loc[test_mask,'logit_mid'].to_numpy(),logit(dec.loc[test_mask,'p_gbdt_base'].to_numpy())]))
    dec.loc[test_mask,'p_driver_roll']=pred_platt(lr_d,logit(dec.loc[test_mask,'p_driver_base'].to_numpy()))
print('dec rolling calibration done',time.time()-t0)

# marginal eval
def eval_marginal(name,p):
    ok=np.isfinite(p)&np.isfinite(yd)
    b=brier(yd[ok],p[ok]); ll=logloss(yd[ok],p[ok])
    return {'name':name,'n':int(ok.sum()),'coverage':float(ok.mean()),'brier':b,'logloss':ll,'mean_p':float(np.mean(p[ok])) if ok.any() else None}
marginal_eval=[]
for nm,col in [('mid_raw','p_mid_raw'),('mid_platt_prior','p_mid_platt_prior'),('mid_roll','p_mid_roll'),('gbdt_raw','p_gbdt_raw'),('gbdt_roll','p_gbdt_roll'),('stack_roll','p_stack_roll'),('driver_raw','p_driver_raw'),('driver_roll','p_driver_roll')]:
    marginal_eval.append(eval_marginal(nm,dec[col].to_numpy()))
okm=dec['model_p'].notna().to_numpy()
if okm.any():
    marginal_eval.append({'name':'model_p','n':int(okm.sum()),'coverage':float(okm.mean()),'brier':brier(yd[okm],dec.loc[okm,'model_p'].clip(0.001,0.999)),'logloss':logloss(yd[okm],dec.loc[okm,'model_p'].clip(0.001,0.999)),'mean_p':float(dec.loc[okm,'model_p'].mean())})
print('marginal',marginal_eval)

# -------- driver attribution --------
drv_gain={}
if hasattr(base_drv,'booster_'):
    imp=base_drv.booster_.feature_importance(importance_type='gain')
    tot=float(np.sum(imp))
    drv_gain={FEATS[i] if i<len(FEATS) else DFEATS[i]: float(imp[i]/tot) for i in range(len(DFEATS))} if tot>0 else {}
# Feature names from LightGBM booster_: get full names
if hasattr(base_drv,'booster_'):
    fn=base_drv.booster_.feature_name()
    imp=base_drv.booster_.feature_importance(importance_type='gain'); tot=float(imp.sum())
    drv_gain={fn[i]:float(imp[i]/tot) for i in range(len(fn))} if tot>0 else {}
driver_gain_share=float(sum(drv_gain.get(k,0) for k in DRV_FEATS))
# favorite directional leg = one higher-mid side per ticker
idx_fav=dec.groupby('ticker',sort=False)['mid'].idxmax().to_numpy()
fav=dec.loc[idx_fav].copy()
fav['miss']=1.0-fav['hit'].astype(float)
fav['exp_miss']=1.0-fav['mid'].astype(float)
fav['resid']=fav['miss']-fav['exp_miss'] # observed minus market expected miss
fav['date']=fav['et_date'].astype(str)
def driver_flags(df):
    ma=pd.to_numeric(df['margin_abs'],errors='coerce'); ts=pd.to_numeric(df['total_surprise'],errors='coerce')
    return {
      'margin_15plus':(ma>=15).fillna(False),
      'margin_8_14':((ma>=8)&(ma<15)).fillna(False),
      'margin_0_7':(ma<8).fillna(False),
      'total_extreme_8plus':(ts.abs()>=8).fillna(False),
      'total_low_le-8':(ts<=-8).fillna(False),
      'total_high_gt8':(ts>8).fillna(False),
      'ot':(pd.to_numeric(df['ot_flag'],errors='coerce')==1).fillna(False),
      'nba_starter_20plus':(pd.to_numeric(df['nba_starter_min_shortfall'],errors='coerce')>=20).fillna(False),
      'goalie_pull':(pd.to_numeric(df['goalie_pull'],errors='coerce')==1).fillna(False),
    }
ff=driver_flags(fav)
fav_stats={}
for k,flag in ff.items():
    f=flag.to_numpy(bool); r=fav['resid'].to_numpy(float); d=fav['date'].to_numpy()
    boot=boot_diff_flag_resid(d,f,r,B=2000)
    fav_stats[k]={'n_flag':int(f.sum()),'n_rest':int((~f).sum()),
      'miss_rate_flag':float(fav.loc[f,'miss'].mean()) if f.any() else None,
      'miss_rate_rest':float(fav.loc[~f,'miss'].mean()) if (~f).any() else None,
      'exp_miss_flag':float(fav.loc[f,'exp_miss'].mean()) if f.any() else None,
      'exp_miss_rest':float(fav.loc[~f,'exp_miss'].mean()) if (~f).any() else None,
      'resid_diff':boot['diff'],'ci':boot['ci'],'p':boot['p']}
def favorite_bucket_table(col):
    g=fav.groupby(col,dropna=False).agg(n=('miss','size'),obs_miss=('miss','mean'),exp_miss=('exp_miss','mean'),resid=('resid','mean'))
    return {str(i):{'n':int(r['n']),'obs_miss':float(r['obs_miss']),'exp_miss':float(r['exp_miss']),'resid':float(r['resid'])} for i,r in g.iterrows()}
fav_tables={'margin_bucket':favorite_bucket_table('margin_bucket'),'total_bucket':favorite_bucket_table('total_bucket'),'ot_flag':favorite_bucket_table('ot_flag'),'goalie_pull':favorite_bucket_table('goalie_pull')}
# starter shortfall bins
fav['starter_cat']=pd.cut(pd.to_numeric(fav['nba_starter_min_shortfall'],errors='coerce'),bins=[-1,0,7,19,1000],labels=['0','1-7','8-19','20+'],include_lowest=True).astype(str)
fav_tables['starter_bin']=favorite_bucket_table('starter_cat')
def primary_driver_row(r):
    ma=pd.to_numeric(pd.Series([r.get('margin_abs')]),errors='coerce').iloc[0]
    ts=pd.to_numeric(pd.Series([r.get('total_surprise')]),errors='coerce').iloc[0]
    ot=pd.to_numeric(pd.Series([r.get('ot_flag')]),errors='coerce').iloc[0]
    st=pd.to_numeric(pd.Series([r.get('nba_starter_min_shortfall')]),errors='coerce').iloc[0]
    gp=pd.to_numeric(pd.Series([r.get('goalie_pull')]),errors='coerce').iloc[0]
    if pd.notna(ma) and ma>=15: return 'margin_blowout_15+'
    if pd.notna(ts) and abs(ts)>=8: return 'total_surprise_extreme_8+'
    if pd.notna(ot) and ot==1: return 'overtime'
    if pd.notna(st) and st>=20: return 'nba_starter_shortfall_20+'
    if pd.notna(gp) and gp==1: return 'goalie_pull'
    if pd.notna(ma) and ma>=8: return 'margin_8_14'
    if pd.notna(ts) and abs(ts)>=3: return 'total_surprise_3_8'
    if pd.notna(st) and st>0: return 'nba_starter_shortfall_lt20'
    return 'normal_close_other'
# vectorized primary driver for fav
def primary_driver_series(df):
    ma=pd.to_numeric(df['margin_abs'],errors='coerce'); ts=pd.to_numeric(df['total_surprise'],errors='coerce')
    ot=pd.to_numeric(df['ot_flag'],errors='coerce'); st=pd.to_numeric(df['nba_starter_min_shortfall'],errors='coerce'); gp=pd.to_numeric(df['goalie_pull'],errors='coerce')
    out=np.full(len(df),'normal_close_other',dtype=object)
    m=pd.notna(ma)&(ma>=15); out[m]='margin_blowout_15+'
    # priority lower gets overwritten only where not already high? Build from highest priority downward
    out[:]='normal_close_other'
    out[(pd.notna(st)&(st>0)).to_numpy()]='nba_starter_shortfall_lt20'
    out[(pd.notna(ts)&(ts.abs()>=3)).to_numpy()]='total_surprise_3_8'
    out[(pd.notna(ma)&(ma>=8)).to_numpy()]='margin_8_14'
    out[(pd.notna(gp)&(gp==1)).to_numpy()]='goalie_pull'
    out[(pd.notna(st)&(st>=20)).to_numpy()]='nba_starter_shortfall_20+'
    out[(pd.notna(ot)&(ot==1)).to_numpy()]='overtime'
    out[(pd.notna(ts)&(ts.abs()>=8)).to_numpy()]='total_surprise_extreme_8+'
    out[(pd.notna(ma)&(ma>=15)).to_numpy()]='margin_blowout_15+'
    return pd.Series(out,index=df.index)
fav['primary_driver']=primary_driver_series(fav)
dec['primary_driver']=primary_driver_series(dec)
fav_primary_miss=fav[fav['miss']==1].groupby('primary_driver').agg(n=('miss','size'),share=('miss','mean'))
fav_primary_all=fav.groupby('primary_driver').agg(n=('miss','size'),miss_rate=('miss','mean'),exp_miss=('exp_miss','mean'),resid=('resid','mean'))
fav_primary_miss_counts=fav[fav['miss']==1]['primary_driver'].value_counts()
driver_attribution={
 'favorite_legs':{'n':int(len(fav)),'miss_rate':float(fav['miss'].mean()),'exp_miss':float(fav['exp_miss'].mean()),'resid':float(fav['resid'].mean())},
 'flags':fav_stats,'tables':fav_tables,
 'primary_driver_misses':{k:{'n_misses':int(v),'share_of_misses':float(v/max(fav['miss'].sum(),1))} for k,v in fav_primary_miss_counts.items()},
 'primary_driver_all':{str(k):{'n':int(r['n']),'miss_rate':float(r['miss_rate']),'exp_miss':float(r['exp_miss']),'resid':float(r['resid'])} for k,r in fav_primary_all.iterrows()},
 'driver_model_gain_share':driver_gain_share,
 'driver_model_top_gain':{k:float(v) for k,v in sorted(drv_gain.items(),key=lambda z:-z[1])[:15]}
}
print('driver attribution done',time.time()-t0)

# driver shuffle placebo on Dec (game-level driver columns permuted within sport+et_date)
drv_cols=['margin_abs','margin_bucket','total_bucket','total_surprise','ot_flag','goalie_pull','nba_starter_min_shortfall']
# game-level driver feature table in order of unique game ids
game_ids=dec['game_id'].astype(str).unique()
dec['_gcode']=pd.Categorical(dec['game_id'].astype(str),categories=game_ids).codes
G=dec.drop_duplicates('_gcode').sort_values('_gcode').reset_index(drop=True)
Gfeat=prep_driver_features(G)[DRV_FEATS]
Gmeta=G[['_gcode','sport','et_date']].copy()
# pregame copy for predictions
X_drv_dec=xdd.copy()
# ensure actual driver features match Gfeat mapped
for c in DRV_FEATS:
    X_drv_dec[c]=Gfeat[c].to_numpy()[dec['_gcode'].to_numpy()]
p_actual=pred_lgb(base_drv,X_drv_dec)
brier_actual=brier(yd,p_actual)
Bsh=100; sh_briers=np.empty(Bsh)
for b in range(Bsh):
    Gsh=Gfeat.copy()
    # permute rows within sport+et_date (group sizes >=2 else within sport)
    for (sp,dt),idx in Gmeta.groupby(['sport','et_date']).groups.items():
        idx=np.asarray(list(idx))
        if len(idx)>=2:
            perm=rng.permutation(idx)
            Gsh.iloc[idx,:]=Gfeat.iloc[perm,:].to_numpy()
    Xsh=X_drv_dec.copy()
    for c in DRV_FEATS:
        Xsh[c]=Gsh[c].to_numpy()[dec['_gcode'].to_numpy()]
    sh_briers[b]=brier(yd,pred_lgb(base_drv,Xsh))
placebo_driver={'B':Bsh,'actual_brier':brier_actual,'shuffled_brier_mean':float(sh_briers.mean()),'shuffled_brier_p05':float(np.percentile(sh_briers,5)),
 'p_placebo':float((1+np.sum(sh_briers<=brier_actual))/(Bsh+1))}
print('driver placebo',placebo_driver,time.time()-t0)

# -------- prior pair residual stats / copula rho --------
def pair_stats(df):
    d=df.copy()
    d['mid_c']=pd.to_numeric(d['mid'],errors='coerce').clip(1e-6,1-1e-6)
    d['r']=pd.to_numeric(d['hit'],errors='coerce').astype(float)-d['mid_c']
    d['side_n']=(d['side'].astype(str).str.lower()=='yes').astype(int)
    d['sport_s']=d['sport'].astype(str)
    d['mkey']=d['sport_s']+'|'+d['market'].astype(str)
    d=d[np.isfinite(d['r'])].copy()
    d['r2']=d['r']*d['r']; d['mc2']=d['mid_c']*d['mid_c']
    keycols=['game_id','sport_s','mkey','side_n']
    gs=d.groupby(keycols,as_index=False).agg(n=('r','size'),sr=('r','sum'),sr2=('r2','sum'),sh=('hit','sum'),sp=('mid_c','sum'),spp=('mc2','sum'))
    agg=defaultdict(lambda:{'n':0.0,'prod':0.0,'sqsym':0.0,'hithit':0.0,'pipj':0.0})
    for gid,grp in gs.groupby('game_id',sort=False):
        arr=grp[['sport_s','mkey','side_n','n','sr','sr2','sh','sp','spp']].values
        sp0=arr[0,0]; G=len(arr)
        for i in range(G):
            _,m_i,side_i,n_i,sr_i,sr2_i,sh_i,sp_i,spp_i=arr[i]
            n_i=int(n_i); sr_i=float(sr_i); sr2_i=float(sr2_i); sh_i=float(sh_i); sp_i=float(sp_i); spp_i=float(spp_i)
            if n_i>=2:
                e=agg[(sp0,m_i,m_i,int(side_i))]
                cnt=n_i*(n_i-1)/2.0
                e['n']+=cnt; e['prod']+=(sr_i*sr_i-sr2_i)/2.0; e['sqsym']+=sr2_i*(n_i-1)/2.0
                e['hithit']+=(sh_i*sh_i-sh_i)/2.0; e['pipj']+=(sp_i*sp_i-spp_i)/2.0
            for j in range(i+1,G):
                _,m_j,side_j,n_j,sr_j,sr2_j,sh_j,sp_j,spp_j=arr[j]
                n_j=int(n_j); sr_j=float(sr_j); sr2_j=float(sr2_j); sh_j=float(sh_j); sp_j=float(sp_j)
                a,b=(m_i,m_j) if m_i<=m_j else (m_j,m_i)
                e=agg[(sp0,a,b,1 if side_i==side_j else 0)]
                e['n']+=n_i*n_j; e['prod']+=sr_i*sr_j; e['sqsym']+=(sr2_i*n_j+sr2_j*n_i)/2.0
                e['hithit']+=sh_i*sh_j; e['pipj']+=sp_i*sp_j
    # subtract opposite sides of same market+same line (same ticker style), vectorized
    gl=d.groupby(['game_id','sport_s','mkey','line','side_n'],as_index=False).agg(n=('r','size'),sr=('r','sum'),sr2=('r2','sum'),sh=('hit','sum'),sp=('mid_c','sum'))
    g1=gl[gl['side_n']==1]; g0=gl[gl['side_n']==0]
    mm=g1.merge(g0,on=['game_id','sport_s','mkey','line'],suffixes=('_1','_0'))
    if len(mm):
        mm['nn']=mm['n_1']*mm['n_0']; mm['prodsub']=mm['sr_1']*mm['sr_0']
        mm['sqsymsub']=(mm['sr2_1']*mm['n_0']+mm['sr2_0']*mm['n_1'])/2.0
        mm['hithitsub']=mm['sh_1']*mm['sh_0']; mm['pipjsub']=mm['sp_1']*mm['sp_0']
        sub=mm.groupby(['sport_s','mkey'],as_index=False)[['nn','prodsub','sqsymsub','hithitsub','pipjsub']].sum()
        for row in sub.itertuples(index=False):
            e=agg[(row.sport_s,row.mkey,row.mkey,0)]
            e['n']-=float(row.nn); e['prod']-=float(row.prodsub); e['sqsym']-=float(row.sqsymsub)
            e['hithit']-=float(row.hithitsub); e['pipj']-=float(row.pipjsub)
    # convert to dict; recompute sport level after subtraction
    out={}
    sport_agg=defaultdict(lambda:{'n':0.0,'prod':0.0,'sqsym':0.0,'hithit':0.0,'pipj':0.0})
    for k,e in agg.items():
        if e['n']<=0: continue
        corr=e['prod']/e['sqsym'] if e['sqsym']>0 else 0.0
        joint=e['hithit']/e['n']; indep=e['pipj']/e['n']; lift=joint/indep if indep>0 else None
        out[k]={'n':int(round(e['n'])),'corr':float(corr),'joint_hit':float(joint),'indep_hit':float(indep),'lift':float(lift) if lift else None}
        sp0=k[0]; se=sport_agg[sp0]
        for f in ['n','prod','sqsym','hithit','pipj']: se[f]+=e[f]
    sport_out={}
    for sp0,e in sport_agg.items():
        if e['n']<=0: continue
        corr=e['prod']/e['sqsym'] if e['sqsym']>0 else 0.0
        joint=e['hithit']/e['n']; indep=e['pipj']/e['n']
        sport_out[sp0]={'n':int(round(e['n'])),'corr':float(corr),'joint_hit':float(joint),'indep_hit':float(indep),'lift':float(joint/indep) if indep>0 else None}
    return out,sport_out

print('prior pair stats start',time.time()-t0)
prior_cat,prior_sport=pair_stats(prior)
print('prior pair stats done',time.time()-t0)
dec_cat,dec_sport=pair_stats(dec)
print('dec pair stats done',time.time()-t0)
# shrinkage -> Gaussian copula rho
K_SHRINK=5000.0
rho_cat={}; rho_sport={}
for sp,s in prior_sport.items():
    c=s['corr']; r_sport=float(np.clip(np.sin(np.pi/2*c),-0.85,0.85))
    rho_sport[sp]=r_sport
for k,s in prior_cat.items():
    sp=k[0]; c=s['corr']; c_sp=prior_sport.get(sp,{}).get('corr',0.0)
    n=s['n']
    c_sh=(n*c+K_SHRINK*c_sp)/(n+K_SHRINK)
    rho_cat[k]=float(np.clip(np.sin(np.pi/2*c_sh),-0.85,0.85))
def get_rho(sport,m1,m2,side1,side2):
    sp=str(sport); a=f'{sp}|{m1}'; b=f'{sp}|{m2}'
    if a>b: a,b=b,a
    key=(sp,a,b,1 if int(side1)==int(side2) else 0)
    if key in rho_cat and prior_cat[key]['n']>=1000:
        return rho_cat[key]
    return rho_sport.get(sp,0.0)
# report top prior categories by n
prior_cat_top=sorted([{'key':list(k),**v} for k,v in prior_cat.items()],key=lambda z:-z['n'])[:30]
print('sport pair prior',prior_sport); print('sport pair dec',dec_sport)

# -------- ticket selection --------
dec['side_n']=(dec['side'].astype(str).str.lower()=='yes').astype(int)
dec['sport_s']=dec['sport'].astype(str)
dec['p_model_fill']=dec['model_p'].where(dec['model_p'].notna(),dec['p_mid_raw'])
H_REAL_USE=H_REAL
# precompute rho tensor for vectorized copula scoring
sports_all=sorted(set(dec['sport_s'].unique())|set(prior['sport'].astype(str).unique()))
markets_all=sorted(set(dec['market'].astype(str).unique())|set(prior['market'].astype(str).unique()))
sp_code={s_:i for i,s_ in enumerate(sports_all)}; mk_code={m_:i for i,m_ in enumerate(markets_all)}
NS,NM=len(sports_all),len(markets_all)
rho_arr=np.zeros((NS,NM,2,NM,2),dtype=np.float32)
for si,sp_ in enumerate(sports_all):
    for mi,m1 in enumerate(markets_all):
        for s1 in (0,1):
            for mj,m2 in enumerate(markets_all):
                for s2 in (0,1):
                    rho_arr[si,mi,s1,mj,s2]=get_rho(sp_,m1,m2,s1,s2)
dec['sport_code']=dec['sport_s'].map(sp_code).astype(int)
dec['market_code']=dec['market'].astype(str).map(mk_code).astype(int)

# per-date static arrays with integer codes for fast greedy
date_arrays={}
for dt in dates_dec:
    sub=dec[dec['et_date'].astype(str)==dt].reset_index(drop=True)
    # integer codes local
    tick_codes=pd.Categorical(sub['ticker'].astype(str)).codes.astype(int)
    game_codes=pd.Categorical(sub['game_id'].astype(str)).codes.astype(int)
    players=sub['player_key'].astype(str); uniq_players={v:i+1 for i,v in enumerate(sorted(set(players[players!=''])))}
    player_codes=players.map(lambda x: uniq_players.get(x,0)).to_numpy(int)
    date_arrays[dt]={'sub':sub,'tick':tick_codes,'game':game_codes,'player':player_codes,
        'ngames':int(game_codes.max()+1) if len(game_codes) else 0,
        'sport':sub['sport_code'].to_numpy(int),'market':sub['market_code'].to_numpy(int),'side':sub['side_n'].to_numpy(int),
        'ask':sub['ask'].to_numpy(float),'p_mid_raw':sub['p_mid_raw'].to_numpy(float),'p_gbdt_roll':sub['p_gbdt_roll'].to_numpy(float),
        'p_model_fill':sub['p_model_fill'].to_numpy(float)}

VARIANTS=['eff','p','lam_-1','lam_05','lam_1','lam_2','lam_3']
def path_greedy(arr,pcol,target_T,mode='indep',variant='eff',max_per_game=2,min_p=None,max_ask=None):
    p=arr[pcol].copy(); ask=arr['ask']; game=arr['game']; ng=arr['ngames']
    tick=arr['tick']; player=arr['player']; sport=arr['sport']; market=arr['market']; side=arr['side']
    valid0=np.isfinite(p)&np.isfinite(ask)&(ask>1e-4)&(ask<0.999999)&(p>1e-6)&(p<1-1e-6)
    if min_p is not None: valid0 &= (p>=min_p)
    if max_ask is not None: valid0 &= (ask<=max_ask)
    alive=valid0.copy(); disabled=np.zeros(len(p),bool)
    chosen_pos=[]; prod=1.0
    game_count=np.zeros(ng,dtype=np.int16); game_existing=np.full(ng,-1,dtype=int)
    max_steps=300
    for _ in range(max_steps):
        if chosen_pos and (1.0/(prod*H_REAL_USE) >= target_T - 1e-12):
            return chosen_pos
        v=alive & (~disabled)
        pos=np.where(v)[0]
        if len(pos)==0:
            return None
        logp=np.log(p[pos]); logask=np.log(ask[pos])
        if mode=='copula' and max_per_game>1:
            pair_mask=(game_count[game[pos]]==1)&(game_existing[game[pos]]>=0)
            if pair_mask.any():
                pp=pos[pair_mask]; jp=game_existing[game[pp]]
                rho=rho_arr[sport[pp],market[pp],side[pp],market[jp],side[jp]]
                joint=bvnorm(p[pp],p[jp],rho); lift=joint/np.maximum(p[pp]*p[jp],1e-18)
                logp=logp.copy(); logp[pair_mask]+=np.log(np.clip(lift,1e-9,None))
        if variant=='eff':
            score=1.0 - (-logp)/(-logask)
        elif variant=='p':
            score=logp
        elif variant=='lam_-1':
            score=logp + 1.0*logask
        elif variant=='lam_05':
            score=logp - 0.5*logask
        elif variant=='lam_1':
            score=logp - 1.0*logask
        elif variant=='lam_2':
            score=logp - 2.0*logask
        elif variant=='lam_3':
            score=logp - 3.0*logask
        else:
            score=logp
        best=int(pos[int(np.argmax(score))])
        chosen_pos.append(best)
        prod*=float(ask[best])
        # disable same ticker and same player
        disabled |= (tick==tick[best])
        if player[best]>0: disabled |= (player==player[best])
        gi=int(game[best])
        if game_count[gi]==0: game_existing[gi]=best
        game_count[gi]+=1
        if game_count[gi]>=max_per_game: disabled |= (game==gi)
        if 1.0/(prod*H_REAL_USE) >= target_T - 1e-12:
            return chosen_pos
    return chosen_pos if (chosen_pos and 1.0/(prod*H_REAL_USE)>=target_T-1e-12) else None

def joint_from_pos(arr,positions,pcol,kind='gauss',max_per_game=2):
    if not positions: return 0.0
    p=arr[pcol]; game=arr['game']; sport=arr['sport']; market=arr['market']; side=arr['side']
    groups={}
    for pos in positions:
        groups.setdefault(int(game[pos]),[]).append(pos)
    out=1.0
    for g,ii in groups.items():
        if len(ii)==1:
            out*=float(np.clip(p[ii[0]],1e-8,1-1e-8))
        elif len(ii)==2:
            i,j=ii
            if kind=='indep' or max_per_game==1:
                out*=float(np.clip(p[i]*p[j],1e-12,1))
            else:
                rho=rho_arr[sport[i],market[i],side[i],market[j],side[j]]
                if kind=='gauss':
                    out*=float(bvnorm(p[i],p[j],rho))
                else:
                    out*=t_joint(p[i],p[j],rho,df=5)
        else:
            for x in ii: out*=float(np.clip(p[x],1e-8,1-1e-8))
    return float(np.clip(out,1e-12,1.0))

def ticket_joint(sub_legs,pcol,kind='gauss',rho_fn=get_rho,df_t=5):
    p=sub_legs[pcol].to_numpy(float); game=sub_legs['game_id'].astype(str).to_numpy()
    sport=sub_legs['sport'].astype(str).to_numpy(); market=sub_legs['market'].astype(str).to_numpy(); side=sub_legs['side_n'].to_numpy(int)
    out=1.0
    for g in np.unique(game):
        ii=np.where(game==g)[0]
        if len(ii)==1:
            out*=float(np.clip(p[ii[0]],1e-8,1-1e-8))
        elif len(ii)==2:
            i,j=ii[0],ii[1]
            rho=rho_fn(sport[i],market[i],market[j],side[i],side[j])
            if kind=='gauss': out*=float(bvnorm(p[i],p[j],rho))
            elif kind=='t': out*=t_joint(p[i],p[j],rho,df=df_t)
            else: out*=float(p[i]*p[j])
        else:
            for x in ii: out*=float(np.clip(p[x],1e-8,1-1e-8))
    return float(np.clip(out,1e-12,1.0))

methods=[
    ('placer_model','placer','p_model_fill',2,0.89,0.90),
    ('indep_opt_mid','indep_opt','p_mid_raw',2,None,None),
    ('copula_opt_mid','copula_opt','p_mid_raw',2,None,None),
    ('indep_opt_gbdt','indep_opt','p_gbdt_roll',2,None,None),
    ('copula_opt_gbdt','copula_opt','p_gbdt_roll',2,None,None),
    ('copula_opt_mid_p1','copula_opt','p_mid_raw',1,None,None),
]
targets=[3,10,100]
tickets=[]
ticket_leg_rows=[]
print('ticket selection start',time.time()-t0)
for dt in dates_dec:
    arr=date_arrays[dt]; sub_all=arr['sub']
    for tname,mode,pcol,maxpg,minp,maxask_ in methods:
        for T in targets:
            sel_pos=None
            if mode=='placer':
                sel_pos=path_greedy(arr,pcol,T,mode='indep',variant='eff',max_per_game=maxpg,min_p=minp,max_ask=maxask_)
            elif mode=='indep_opt':
                best_obj=-1.0
                for v in VARIANTS:
                    pos=path_greedy(arr,pcol,T,mode='indep',variant=v,max_per_game=maxpg)
                    if not pos: continue
                    obj=joint_from_pos(arr,pos,pcol,kind='indep',max_per_game=maxpg)
                    if obj>best_obj: best_obj=obj; sel_pos=pos
            elif mode=='copula_opt':
                best_obj=-1.0
                for v in VARIANTS:
                    pos=path_greedy(arr,pcol,T,mode='copula',variant=v,max_per_game=maxpg)
                    if not pos: continue
                    obj=joint_from_pos(arr,pos,pcol,kind='gauss',max_per_game=maxpg)
                    if obj>best_obj: best_obj=obj; sel_pos=pos
            if not sel_pos:
                tickets.append({'et_date':dt,'method':tname,'target':T,'feasible':False,'n_legs':0})
                continue
            legs=sub_all.iloc[sel_pos].copy()
            prod_ask=float(np.prod(legs['ask'].to_numpy(float)))
            gross_price=float(prod_ask*H_REAL_USE)
            fee=fee_rule(gross_price)
            allin=float(gross_price+fee)
            p_ind=float(np.prod(legs[pcol].to_numpy(float)))
            p_g=ticket_joint(legs,pcol,'gauss'); p_t=ticket_joint(legs,pcol,'t')
            win=1.0 if (legs['hit'].astype(float).to_numpy()>=1).all() else 0.0
            profit=float(win-allin); roi=float(profit/allin)
            rec={'et_date':dt,'method':tname,'target':T,'feasible':True,'n_legs':int(len(legs)),'n_games':int(legs['game_id'].nunique()),
                 'n_sports':int(legs['sport'].nunique()),'prod_ask':prod_ask,'gross_price':gross_price,'fee':fee,'allin_cost':allin,
                 'gross_net_payout_multiple':float(1.0/gross_price),'allin_payout_multiple':float(1.0/allin),
                 'p_indep':p_ind,'p_gauss':p_g,'p_t':p_t,'win':win,'profit':profit,'roi':roi,
                 'n_miss_legs':int((legs['hit'].astype(float)<1).sum()),
                 'tickers':'|'.join(legs['ticker'].astype(str).tolist()),
                 'legs_json':json.dumps([{'ticker':str(r['ticker']),'side':str(r['side']),'sport':str(r['sport']),'market':str(r['market']),
                    'player':'' if pd.isna(r.get('player')) else str(r.get('player')),'team':'' if pd.isna(r.get('team')) else str(r.get('team')),'game_id':str(r['game_id']),'line':None if pd.isna(r.get('line')) else float(r['line']),
                    'ask':float(r['ask']),'p':float(r[pcol]),'hit':int(r['hit'])} for _,r in legs.iterrows()])}
            tickets.append(rec)
            for _,r in legs.iterrows():
                ticket_leg_rows.append({'et_date':dt,'method':tname,'target':T,'ticker':str(r['ticker']),'side':str(r['side']),
                  'sport':str(r['sport']),'market':str(r['market']),'player':'' if pd.isna(r.get('player')) else str(r.get('player')),'game_id':str(r['game_id']),
                  'ask':float(r['ask']),'p_mid':float(r['p_mid_raw']),'p_gbdt':float(r['p_gbdt_roll']),'hit':int(r['hit']),
                  'primary_driver':r['primary_driver']})
print('ticket selection done',time.time()-t0)
tick_df=pd.DataFrame(tickets)
feas=tick_df[tick_df['feasible']==True].copy()
feas['brier_indep']=(feas['win']-feas['p_indep'])**2
feas['brier_gauss']=(feas['win']-feas['p_gauss'])**2
feas['brier_t']=(feas['win']-feas['p_t'])**2
feas['cost']=feas['allin_cost']
feas['miss_pred_gauss']=1-feas['p_gauss']
feas['miss_real']=1-feas['win']
tleg=pd.DataFrame(ticket_leg_rows)
if len(tleg):
    tleg['miss']=(tleg['hit']<1).astype(float)
    tleg_miss_by_driver={}
    for method in tleg['method'].unique():
        z=tleg[(tleg['method']==method)&(tleg['miss']==1)]
        tleg_miss_by_driver[method]={str(k):int(v) for k,v in z['primary_driver'].value_counts().items()}
    tleg_primary={str(k):{'n_legs':int(len(tleg)),'n_misses':int((tleg['miss']==1).sum()),'miss_rate':float(tleg['miss'].mean()),
       'misses_by_driver':{str(k):int(v) for k,v in tleg[tleg['miss']==1]['primary_driver'].value_counts().items()}} for k in ['ALL']}
else:
    tleg_miss_by_driver={}; tleg_primary={}

# aggregate ticket metrics
def sum_tickets(df):
    if len(df)==0: return None
    out={'n_tickets':int(len(df)),'n_dates':int(df['et_date'].nunique()),'mean_n_legs':float(df['n_legs'].mean()),'mean_n_games':float(df['n_games'].mean()),
         'mean_prod_ask':float(df['prod_ask'].mean()),'mean_gross_price':float(df['gross_price'].mean()),'mean_fee':float(df['fee'].mean()),'mean_allin_cost':float(df['allin_cost'].mean()),
         'mean_p_indep':float(df['p_indep'].mean()),'mean_p_gauss':float(df['p_gauss'].mean()),'mean_p_t':float(df['p_t'].mean()),
         'realized_win_rate':float(df['win'].mean()),'wins':int(df['win'].sum()),
         'brier_indep':float(df['brier_indep'].mean()),'brier_gauss':float(df['brier_gauss'].mean()),'brier_t':float(df['brier_t'].mean()),
         'logloss_indep':logloss(df['win'],df['p_indep']),'logloss_gauss':logloss(df['win'],df['p_gauss']),'logloss_t':logloss(df['win'],df['p_t']),
         'calib_gap_gauss':float(df['p_gauss'].mean()-df['win'].mean()),'calib_gap_t':float(df['p_t'].mean()-df['win'].mean()),
         'roi':float(df['profit'].sum()/df['cost'].sum()),'mean_ticket_roi':float(df['roi'].mean()),
         'mean_pred_ev_gauss':float((df['p_gauss']-df['cost']).mean()),'mean_realized_ev':float((df['win']-df['cost']).mean()),
         'n_miss_legs':int(df['n_miss_legs'].sum())}
    r=boot_dates_ratio(df['et_date'],df['profit'],df['cost']); out['roi_ci']=r['ci']; out['roi_p']=r['p']
    return out
ticket_summary={}
for method in [m[0] for m in methods]:
    ticket_summary[method]={}
    for T in targets:
        ticket_summary[method][str(T)]=sum_tickets(feas[(feas['method']==method)&(feas['target']==T)])
    ticket_summary[method]['pooled']=sum_tickets(feas[feas['method']==method])
print('tickets summary built',time.time()-t0)

# -------- bootstrap tests / ledger --------
ledger=[]
def add_test(id,family,stat,p,n,desc):
    ledger.append({'id':id,'family':family,'stat':None if stat is None else float(stat),'p':None if p is None else float(p),'n':int(n),'desc':desc})

# marginal tests (dec date clustered)
for test_id,pA,pB,label in [
    ('gbdt_roll_minus_mid_roll_brier','p_gbdt_roll','p_mid_roll','GBDT rolling vs calibrated mid Brier (positive=mid better)'),
    ('mid_platt_prior_minus_mid_roll_brier','p_mid_platt_prior','p_mid_roll','prior Platt mid vs rolling mid Brier'),
    ('stack_roll_minus_mid_roll_brier','p_stack_roll','p_mid_roll','stacked mid+GBDT vs mid rolling Brier'),
    ('driver_roll_minus_mid_roll_brier','p_driver_roll','p_mid_roll','ex-post driver GBDT vs mid rolling Brier'),
    ('driver_roll_minus_gbdt_roll_brier','p_driver_roll','p_gbdt_roll','ex-post driver GBDT vs pregame GBDT Brier'),
]:
    a=(yd-dec[pA].to_numpy())**2; b=(yd-dec[pB].to_numpy())**2
    vals=b-a  # positive means pA better (lower brier A? wait b=Brier of B, a=Brier of A; positive means B worse -> A better)
    bs=boot_dates_date_metric(dec['et_date'].astype(str).to_numpy(),vals,B=2000)
    add_test(test_id,'marginal',bs['mean'],bs['p'],len(dec),f'{label}: mean paired Brier diff={fmt(bs["mean"],6)} CI={bs["ci"]}')
    ledger[-1]['ci']=bs['ci']; ledger[-1]['n_dates']=bs['n_dates']
# model_p if coverage
if okm.any():
    # only rows where model_p available; paired mid_roll
    vals=(yd[okm]-dec.loc[okm,'p_mid_roll'].to_numpy())**2 - (yd[okm]-dec.loc[okm,'model_p'].clip(0.001,0.999).to_numpy())**2
    bs=boot_dates_date_metric(dec.loc[okm,'et_date'].astype(str).to_numpy(),vals,B=2000)
    add_test('model_p_minus_mid_roll_brier','marginal',bs['mean'],bs['p'],int(okm.sum()),'model_p vs rolling mid Brier (positive=model_p better); subset coverage')
    ledger[-1]['ci']=bs['ci']
# prior walk-forward gbdt vs mid (per-date mean)
wf=prior_wf[prior_wf['tested']].copy()
wf['d_brier']=(wf['y']-wf['mid_raw'])**2 - (wf['y']-wf['gbdt_raw'])**2
# aggregate by date
wf_date=wf.groupby('date')['d_brier'].mean().reset_index()
bs=boot_dates_date_metric(wf_date['date'],wf_date['d_brier'],B=2000)
add_test('prior_wf_gbdt_vs_mid_brier','marginal',bs['mean'],bs['p'],len(wf),'prior walk-forward paired Brier mid - GBDT (positive=GBDT better)')
ledger[-1]['ci']=bs['ci']
# driver placebo
add_test('driver_model_shuffled_driver_placebo','driver',placebo_driver['actual_brier']-placebo_driver['shuffled_brier_mean'],placebo_driver['p_placebo'],len(dec),'actual vs 100 shuffled game-driver labels Brier (negative actual better)')
ledger[-1]['ci']=[None,None]; ledger[-1]['placebo_B']=placebo_driver['B']
# driver favorite leg flag lift tests
for k in ['margin_15plus','total_extreme_8plus','total_low_le-8','total_high_gt8','ot','nba_starter_20plus','goalie_pull']:
    f=fav_stats.get(k)
    if f and f['resid_diff'] is not None:
        add_test(f'fav_driver_lift_{k}','driver_lift',f['resid_diff'],f['p'],f['n_flag']+f['n_rest'],f'favorite-leg obs-minus-exp miss rate difference flag vs rest ({k})')
        ledger[-1]['ci']=f['ci']
# ticket tests
def pair_ticket_test(id,method_a,method_b,metric,colfunc,desc,family='ticket'):
    A=feas[feas['method']==method_a]; B=feas[feas['method']==method_b]
    m=A.merge(B,on=['et_date','target'],suffixes=('_a','_b'))
    if len(m)==0: return
    va=colfunc(m,'a'); vb=colfunc(m,'b')
    vals=va-vb
    bs=boot_dates_date_metric(m['et_date'],vals,B=2000)
    add_test(id,family,bs['mean'],bs['p'],len(m),desc)
    ledger[-1]['ci']=bs['ci']; ledger[-1]['n_dates']=bs['n_dates']
# roi tests each method pooled
for method in [m[0] for m in methods]:
    z=feas[feas['method']==method]
    if len(z)==0: continue
    r=boot_dates_ratio(z['et_date'],z['profit'],z['cost'],B=2000)
    add_test(f'roi_positive_{method}','ticket_roi',r['mean'],r['p'],len(z),f'cost-weighted net ROI vs 0 fee+tax (pooled targets, max {len(z)} tickets)')
    ledger[-1]['ci']=r['ci']
# method comparisons paired by date+target
pair_ticket_test('copula_opt_mid_minus_indep_opt_mid_roi','copula_opt_mid','indep_opt_mid','roi',lambda m,s: m[f'roi_{s}'],'paired ticket ROI diff: copula_opt_mid - indep_opt_mid')
pair_ticket_test('copula_opt_mid_minus_placer_model_roi','copula_opt_mid','placer_model','roi',lambda m,s: m[f'roi_{s}'],'paired ticket ROI diff: copula_opt_mid - placer_model')
pair_ticket_test('copula_opt_gbdt_minus_indep_opt_gbdt_roi','copula_opt_gbdt','indep_opt_gbdt','roi',lambda m,s: m[f'roi_{s}'],'paired ticket ROI diff: copula_opt_gbdt - indep_opt_gbdt')
pair_ticket_test('copula_opt_mid_p1_minus_indep_opt_mid_roi','copula_opt_mid_p1','indep_opt_mid','roi',lambda m,s: m[f'roi_{s}'],'paired ticket ROI diff: copula_opt_mid_p1 - indep_opt_mid')
pair_ticket_test('copula_opt_mid_minus_indep_opt_mid_winrate','copula_opt_mid','indep_opt_mid','win',lambda m,s: m[f'win_{s}'],'paired ticket win-rate diff: copula_opt_mid - indep_opt_mid')
pair_ticket_test('copula_opt_mid_minus_indep_opt_mid_brier_gauss','copula_opt_mid','indep_opt_mid','brier',lambda m,s: m[f'brier_indep_{s}']-m[f'brier_gauss_{s}'],'paired predicted Brier improvement: independence - Gaussian Brier within selected tickets')
pair_ticket_test('copula_opt_gbdt_minus_indep_opt_gbdt_brier_gauss','copula_opt_gbdt','indep_opt_gbdt','brier',lambda m,s: m[f'brier_indep_{s}']-m[f'brier_gauss_{s}'],'paired predicted Brier improvement from copula (GBDT marginal tickets)')
pair_ticket_test('brier_gauss_minus_t_copula_opt_mid','copula_opt_mid','copula_opt_mid','brier',lambda m,s: m['brier_gauss_a']-m['brier_t_a'],'within copula_opt_mid tickets: Gaussian Brier - t5 Brier (positive=t better)')
# BH/Holm
def q_bh(pvals):
    p=np.asarray(pvals,float); m=len(p); order=np.argsort(p); q=np.empty(m); prev=1.0
    for rank in range(m-1,-1,-1):
        i=order[rank]; val=min(prev, p[i]*m/(rank+1)); q[i]=val; prev=val
    return q
def q_holm(pvals):
    p=np.asarray(pvals,float); m=len(p); order=np.argsort(p); q=np.empty(m); prev=0.0
    for rank,i in enumerate(order):
        val=min(1.0,(m-rank)*p[i]); val=max(prev,val); q[i]=val; prev=val
    return q
pvals=[(t['p'] if t['p'] is not None else 1.0) for t in ledger]
qbh=q_bh(pvals); qh=q_holm(pvals)
for t,qb,qh_ in zip(ledger,qbh,qh):
    t['q_bh']=float(qb); t['q_holm']=float(qh_); t['sig_bh_05']=bool(qb<0.05); t['sig_holm_05']=bool(qh_<0.05)
ledger_summary={'n_tests':len(ledger),'n_p_lt_05':int(sum((t['p'] or 1)<0.05 for t in ledger)),'n_bh_sig_05':int(sum(t['sig_bh_05'] for t in ledger)),'n_holm_sig_05':int(sum(t['sig_holm_05'] for t in ledger)),
 'families':sorted(set(t['family'] for t in ledger))}

# -------- report JSON --------
# helper to convert nested NaN
def clean(o):
    if isinstance(o,dict): return {str(k):clean(v) for k,v in o.items()}
    if isinstance(o,list): return [clean(v) for v in o]
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,(np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o,np.bool_): return bool(o)
    if isinstance(o,float) and not np.isfinite(o): return None
    return o
out={
 'study':'FBQ-AC1230-3 miss-hazard diversification',
 'status':'research only; no bets; read-only DBs; paper evaluation',
 'generated_utc':pd.Timestamp.utcnow().isoformat(),
 'h_real_correlation_tax':H_REAL,
 'h_real_source':'fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json overall.median_h_gross',
 'fee_rule':'ceil(0.07*p*(1-p)*100)/100 per $1 payout contract; allin=gross_price+fee',
 'target_definition':'net correlation-taxed payout multiple 1/(prod_ask*H_REAL) >= target (3,10,100); fee applied on top',
 'panel':{'prior_rows':int(len(prior)),'prior_by_sport':prior['sport'].value_counts().to_dict(),'dec_rows':int(len(dec)),'dec_by_sport':dec['sport'].value_counts().to_dict(),'dec_dates':dates_dec,'n_dec_dates':len(dates_dec)},
 'marginal_walk_forward':fold_metrics,
 'marginal_dec':marginal_eval,
 'copula_prior':{'sport_stats':prior_sport,'top_categories':prior_cat_top,'rho_sport':rho_sport,'n_categories':len(prior_cat),'shrink_k':K_SHRINK,'cross_game_assumption':'independent blocks across games'},
 'copula_dec_realized':{'sport_stats':dec_sport},
 'driver_attribution':driver_attribution,
 'driver_placebo':placebo_driver,
 'ticket_summary':ticket_summary,
 'ticket_leg_misses':{'by_method':tleg_miss_by_driver,'overall':tleg_primary},
 'ledger_summary':ledger_summary,
 'ledger':ledger,
 'feasible_tickets':clean(feas.drop(columns=['legs_json']).to_dict(orient='records')),
 'dec_model_info':{'mid_roll_brier':brier(yd,dec['p_mid_roll']),'gbdt_roll_brier':brier(yd,dec['p_gbdt_roll']),'stack_roll_brier':brier(yd,dec['p_stack_roll']),'driver_roll_brier':brier(yd,dec['p_driver_roll']),
   'mid_roll_logloss':logloss(yd,dec['p_mid_roll']),'gbdt_roll_logloss':logloss(yd,dec['p_gbdt_roll']),'driver_roll_logloss':logloss(yd,dec['p_driver_roll'])},
 'runtime_sec':float(time.time()-t0)
}
OUT_JSON.write_text(json.dumps(clean(out),indent=2))
print('wrote',OUT_JSON,'in',round(time.time()-t0,1),'s')
print('SUMMARY')
print(json.dumps(clean({'marginal_dec':marginal_eval,'driver_placebo':placebo_driver,'ledger_summary':ledger_summary,'ticket_summary':ticket_summary}),indent=2)[:12000])
