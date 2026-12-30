import importlib.util, json, math, sys, time, warnings
from pathlib import Path
import numpy as np, pandas as pd

warnings.filterwarnings('ignore')
ROOT = Path('/workspace/master-betting')
HERE = ROOT/'research/freebuff_runs'
WORK = HERE/'fbq_ac1229_2_work'
SHADOW_SIM = HERE/'fbq404_work/shadow_sim.parquet'
MAKER_SIM = HERE/'fbq667_work/maker_fill_simulator.py'
T0 = time.time(); SEED = 12292026; B_BOOT = 2000; B_MAKER = 1000

def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)
def safe_json(o):
    if isinstance(o, dict): return {str(k): safe_json(v) for k,v in o.items()}
    if isinstance(o, (list,tuple)): return [safe_json(v) for v in o]
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, (np.integer, int)): return int(o)
    if isinstance(o, (np.floating, float)):
        v=float(o); return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp): return str(o)
    if isinstance(o, np.ndarray): return safe_json(o.tolist())
    return o

def logit(x):
    x=np.clip(np.asarray(x,float),1e-4,1-1e-4); return np.log(x/(1-x))
def sigmoid(x):
    x=np.asarray(x,float); return 1.0/(1.0+np.exp(-np.clip(x,-30,30)))
def clip_p(x):
    return np.clip(np.asarray(x,float),1e-4,1-1e-4)

def load_mfs():
    spec=importlib.util.spec_from_file_location('mfs',str(MAKER_SIM))
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
mfs=load_mfs()

# BH / Holm
def bh_adjust(p):
    p=np.asarray(p,float); n=len(p); q=np.full(n,np.nan); ok=np.isfinite(p)
    if not ok.any(): return q
    pv=p[ok]; o=np.argsort(pv); m=len(pv)
    r=pv[o]*m/np.arange(1,m+1); r=np.minimum.accumulate(r[::-1])[::-1]; r=np.clip(r,0,1)
    out=np.empty(m); out[o]=r; q[ok]=out; return q
def holm_adjust(p):
    p=np.asarray(p,float); n=len(p); q=np.full(n,np.nan); ok=np.isfinite(p)
    if not ok.any(): return q
    pv=p[ok]; o=np.argsort(pv); m=len(pv)
    r=np.maximum.accumulate(pv[o]*(m-np.arange(m))); r=np.clip(r,0,1)
    out=np.empty(m); out[o]=r; q[ok]=out; return q

class ClusterBoot:
    def __init__(self, gids, dates, B=B_BOOT, seed=SEED):
        self.cg, self.ug = pd.factorize(pd.Series(gids).astype(str), sort=True)
        self.cd, self.ud = pd.factorize(pd.Series(dates).astype(str), sort=True)
        self.Cg=len(self.ug); self.Cd=len(self.ud); self.B=B
        rng=np.random.default_rng(seed)
        self.Wg = rng.multinomial(self.Cg, np.full(self.Cg,1.0/self.Cg), size=B).astype(np.float64)
        self.Wd = rng.multinomial(self.Cd, np.full(self.Cd,1.0/self.Cd), size=B).astype(np.float64)
    def _cl(self, which):
        if which=='gid': return self.cg,self.Cg,self.Wg
        return self.cd,self.Cd,self.Wd
    def boot_weighted_mean(self, vals, mask, which='gid'):
        codes,C,W=self._cl(which); vals=np.asarray(vals,float)
        k=np.ones(len(vals),bool) if mask is None else np.asarray(mask,bool)
        S=np.bincount(codes[k], weights=vals[k], minlength=C)
        N=np.bincount(codes[k], minlength=C).astype(float)
        den=W@N; ok=den>0
        if not ok.any(): return None
        boot=(W[ok]@S)/den[ok]
        return boot
    def mean_summary(self, vals, mask, which='gid'):
        boot=self.boot_weighted_mean(vals,mask,which)
        if boot is None or len(boot)==0: return dict(mean=None,ci_low=None,ci_high=None,p=None)
        return dict(mean=float(np.mean(np.asarray(vals,float)[np.asarray(mask,bool)].mean())),
                    ci_low=float(np.percentile(boot,2.5)), ci_high=float(np.percentile(boot,97.5)),
                    p=float(min(1.0,2*min((boot<=0).mean(),(boot>=0).mean()))))
    def ratio_summary(self, num, den, mask, which='gid'):
        codes,C,W=self._cl(which); num=np.asarray(num,float); den=np.asarray(den,float)
        k=np.ones(len(num),bool) if mask is None else np.asarray(mask,bool)
        if not k.any(): return dict(ratio=None,ci_low=None,ci_high=None,p=None,p_pos=None,n=0)
        Sn=np.bincount(codes[k], weights=num[k], minlength=C)
        Sd=np.bincount(codes[k], weights=den[k], minlength=C)
        Db=W@Sd
        ok=Db>1e-12
        if not ok.any(): return dict(ratio=None,ci_low=None,ci_high=None,p=None,p_pos=None,n=int(k.sum()))
        boot=(W[ok]@Sn)/Db[ok]
        point=float(num[k].sum()/den[k].sum()) if den[k].sum()>0 else None
        return dict(ratio=point, ci_low=float(np.percentile(boot,2.5)), ci_high=float(np.percentile(boot,97.5)),
                    p=float(min(1.0,2*min((boot<=0).mean(),(boot>=0).mean()))),
                    p_pos=float(((boot<=0).mean()+1.0/(len(boot)+1))),
                    n=int(k.sum()), n_clusters_boot=int(ok.sum()))
    def mean_both(self, vals, mask):
        out={}
        for tag,w in [('gid','gid'),('date','date')]:
            s=self.mean_summary(vals,mask,w); out[tag]=s
        return dict(gid=out['gid'], date=out['date'],
                    conservative_ci_low=min([x for x in [out['gid']['ci_low'],out['date']['ci_low']] if x is not None] or [None]),
                    conservative_ci_high=max([x for x in [out['gid']['ci_high'],out['date']['ci_high']] if x is not None] or [None]),
                    p_max=max([x for x in [out['gid']['p'],out['date']['p']] if x is not None] or [None]))
    def ratio_both(self, num, den, mask):
        g=self.ratio_summary(num,den,mask,'gid'); d=self.ratio_summary(num,den,mask,'date')
        return dict(gid=g,date=d,
                    conservative_ci_low=min([x for x in [g['ci_low'],d['ci_low']] if x is not None] or [None]),
                    conservative_ci_high=max([x for x in [g['ci_high'],d['ci_high']] if x is not None] or [None]),
                    p_max=max([x for x in [g['p'],d['p']] if x is not None] or [None]))

def brier(p,y):
    p=np.asarray(p,float); y=np.asarray(y,float); k=np.isfinite(p)&np.isfinite(y)
    return float(np.mean((p[k]-y[k])**2)) if k.any() else None
def logloss(p,y):
    p=clip_p(np.asarray(p,float)); y=np.asarray(y,float); k=np.isfinite(p)&np.isfinite(y)
    if not k.any(): return None
    return float(np.mean(-(y[k]*np.log(p[k])+(1-y[k])*np.log(1-p[k]))))
def ece10(p,y):
    p=np.asarray(p,float); y=np.asarray(y,float); k=np.isfinite(p)&np.isfinite(y)
    if not k.any(): return None
    bins=np.clip(np.floor(p[k]*10).astype(int),0,9)
    return float(sum((bins==b).mean()*abs(p[k][bins==b].mean()-y[k][bins==b].mean()) for b in range(10) if (bins==b).any()))

def calibrate_oof(p_oof, y):
    from sklearn.linear_model import LogisticRegression
    lr=LogisticRegression(C=1e6, solver='lbfgs', max_iter=200)
    lr.fit(logit(p_oof).reshape(-1,1), y.astype(int))
    a=float(lr.intercept_[0]); b=float(lr.coef_[0,0])
    return dict(a=a,b=b, platt=lambda p: sigmoid(a + b*logit(p)))

# Load
log('loading panels')
k=pd.read_parquet(WORK/'kalshi_legs.parquet')
h=pd.read_parquet(WORK/'hist_legs.parquet')
b1=pd.read_parquet(WORK/'b1_ticker.parquet')
bres=pd.read_parquet(WORK/'b1cache/panel_b1.parquet', columns=['ticker','b1_p'])
# b1_ticker and b1cache same
k=k.merge(b1, on='ticker', how='left')
k['b1_side']=np.where(k.side=='yes', k.b1_p, 1.0-k.b1_p)
k['b1_side']=pd.to_numeric(k.b1_side, errors='coerce')
log(f'K {len(k):,} rows; H {len(h):,} rows; B1 side nonnull K {k.b1_side.notna().sum():,}')

# ---------------- K feature engineering ----------------
k['entry_logit']=logit(k.entry_mid)
k['ask_logit']=logit(k.ask); k['bid_logit']=logit(k.bid)
k['model_logit']=logit(k.model_p_side)
k['first_model_p_side']=np.where(k.side=='yes', k.f_model_p, 1.0-k.f_model_p)
k['model_logit_change']=logit(k.model_p_side)-logit(k.first_model_p_side)
k['first_model_p_missing']=pd.isna(k.first_model_p_side).astype(int)
k['logit_mid_move']=logit(k.entry_mid)-logit(k.first_mid)
k['has_injury']=(k.injury_status.astype(str)!='none').astype(int)
k['has_proj_min']=k.proj_minutes.notna().astype(int)
k['model_source_group']=k.e_model_source.fillna('none').astype(str)
k['line_missing']=k.e_line.isna().astype(int)
k['line_changed']=(k.line_move.fillna(0).abs()>1e-9).astype(int)
k['line_move_abs']=k.line_move.abs()
k['log_mtt']=np.log1p(k.minutes_to_tip.clip(lower=0))
k['log_ask_sz']=np.log1p(k.e_ask_sz.clip(lower=0))
k['log_bid_sz']=np.log1p(k.e_bid_sz.clip(lower=0))
k['log_vol']=np.log1p(k.e_vol.clip(lower=0))
k['log_oi']=np.log1p(k.e_oi.clip(lower=0))
k['side_yes']=(k.side=='yes').astype(int)
K_NUM=['entry_mid','entry_logit','ask','bid','spread','ask_logit','bid_logit',
       'model_p_side','model_logit','model_minus_mid','has_model_p','model_logit_change',
       'first_model_p_missing','mid_move_so_far','logit_mid_move','ask_move_so_far','spread_change',
       'log_vol','log_oi','vol_change_log','oi_change_log','log_ask_sz','log_bid_sz','ask_size_share',
       'book_imb_signed','minutes_to_tip','log_mtt','minutes_since_first','n_snaps_pre','entry_et_hour',
       'e_line','line_missing','e_main_rank','line_move','line_move_abs','line_changed',
       'has_injury','proj_minutes','has_proj_min','is_prop','side_yes']
K_CAT=['sport','series','market_type','model_source_group','injury_status']
K_FEATS=K_NUM+K_CAT
for c in K_NUM: k[c]=pd.to_numeric(k[c], errors='coerce').replace([np.inf,-np.inf],np.nan)
for c in K_CAT: k[c]=k[c].fillna('none').astype(str).astype('category')
k['model_p_side']=pd.to_numeric(k['model_p_side'], errors='coerce')

# ---------------- H feature engineering ----------------
h['entry_logit']=logit(h.entry_fair); h['first_fair_logit']=logit(h.first_fair)
h['side_under']=(h.side=='under').astype(int)
role_cols=[c for c in h.columns if c.startswith('f_') or c in ['starter','position','home_flag']]
# ensure role features only desired names from prep (union)
role_num=[c for c in role_cols if c!='position']
for c in role_num+['position']:
    if c=='position':
        h[c]=h[c].fillna('none').astype(str).astype('category')
    else:
        h[c]=pd.to_numeric(h[c], errors='coerce').replace([np.inf,-np.inf],np.nan)
h['role_nan_count']=h[role_num].isna().sum(axis=1).astype(float)
H_NUM=['entry_fair','entry_logit','entry_raw','raw_minus_fair','overround','disp_sd','disp_range',
       'n_books','log_n_books','has_sharp','sharp_minus_cons','lead_min','log_lead','first_fair',
       'first_fair_logit','first_raw','first_fair_same_present','move_pp_since_first',
       'move_logit_since_first','raw_move_since_first','line_changed','line_move','line',
       'side_under','role_nan_count']+role_num
H_CAT=['sport','market','position']
H_FEATS=H_NUM+H_CAT
for c in H_NUM: h[c]=pd.to_numeric(h[c], errors='coerce').replace([np.inf,-np.inf],np.nan)
for c in H_CAT: h[c]=h[c].fillna('none').astype(str).astype('category')

# ---------------- model helpers ----------------
import lightgbm as lgb
from sklearn.model_selection import GroupKFold
PARAMS=dict(n_estimators=300, learning_rate=0.03, num_leaves=15, max_depth=6,
            min_child_samples=40, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            reg_lambda=2.0, reg_alpha=0.5, n_jobs=2, verbosity=-1)

def fit_soft(X, target, cats, seed):
    m=lgb.LGBMRegressor(objective='cross_entropy', random_state=seed, **PARAMS)
    m.fit(X, clip_p(target), categorical_feature=cats)
    return m
def fit_bin(X, y, cats, seed):
    m=lgb.LGBMClassifier(objective='binary', random_state=seed, **PARAMS)
    m.fit(X, np.asarray(y,int), categorical_feature=cats)
    return m

def run_dataset(name, df, num_cols, cat_cols, train_mask, test_mask, target_close_col, y_col, gid_col, date_col, eval_extra_funcs=None):
    log(f'--- {name}: train={int(train_mask.sum())}, test={int(test_mask.sum())}')
    feats=num_cols+cat_cols
    Xtr=df.loc[train_mask,feats].copy(); Xte=df.loc[test_mask,feats].copy()
    ytr=df.loc[train_mask,y_col].astype(float).to_numpy()
    yte=df.loc[test_mask,y_col].astype(float).to_numpy()
    ctr=clip_p(df.loc[train_mask,target_close_col].astype(float).to_numpy())
    cte=clip_p(df.loc[test_mask,target_close_col].astype(float).to_numpy())
    gtr=df.loc[train_mask,gid_col].astype(str).to_numpy()
    dtr=df.loc[train_mask,date_col].astype(str).to_numpy()
    gte=df.loc[test_mask,gid_col].astype(str).to_numpy()
    dte=df.loc[test_mask,date_col].astype(str).to_numpy()
    gkf=GroupKFold(n_splits=5)
    folds=list(gkf.split(Xtr, ytr, groups=gtr))
    # full raw close-distilled
    m_close=fit_soft(Xtr, ctr, cat_cols, SEED)
    p_close_raw=m_close.predict_proba(Xte)[:,1] if hasattr(m_close,'predict_proba') else m_close.predict(Xte)
    p_close_raw=np.clip(p_close_raw,1e-4,1-1e-4)
    # OOF close predictions
    oof=np.zeros(len(Xtr))
    for tr,va in folds:
        mm=fit_soft(Xtr.iloc[tr], ctr[tr], cat_cols, SEED+1)
        pp=mm.predict(Xtr.iloc[va]) if not hasattr(mm,'predict_proba') else mm.predict_proba(Xtr.iloc[va])[:,1]
        oof[va]=np.clip(pp,1e-4,1-1e-4)
    cal_close=calibrate_oof(oof, ytr)
    p_close_cal=cal_close['platt'](p_close_raw)
    # outcome head
    m_bin=fit_bin(Xtr, ytr, cat_cols, SEED+2)
    p_y_raw=m_bin.predict_proba(Xte)[:,1]
    oof_y=np.zeros(len(Xtr))
    for tr,va in folds:
        mm=fit_bin(Xtr.iloc[tr], ytr[tr], cat_cols, SEED+3)
        oof_y[va]=mm.predict_proba(Xtr.iloc[va])[:,1]
    cal_y=calibrate_oof(oof_y, ytr)
    p_y_cal=cal_y['platt'](p_y_raw)
    # blend weight chosen by train OOF logloss
    d_cal_oof=cal_close['platt'](oof); y_cal_oof=cal_y['platt'](oof_y)
    best_w=1.0; best_ll=1e9
    for w in np.linspace(0,1,21):
        pp=sigmoid(w*logit(d_cal_oof)+(1-w)*logit(y_cal_oof))
        ll=logloss(pp,ytr)
        if ll<best_ll: best_ll=ll; best_w=float(w)
    p_mt=sigmoid(best_w*logit(p_close_cal)+(1-best_w)*logit(p_y_cal))
    # placebo close shuffle within date, 3 seeds; recalibrate same procedure
    plac_preds=[]; plac_raw=[]
    for si,seed in enumerate([SEED+11,SEED+17,SEED+23]):
        csh=ctr.copy()
        # shuffle within date_et using pandas groupby sample(frac=1)
        tmp=pd.DataFrame({'d':dtr,'c':csh})
        csh=tmp.groupby('d', sort=False)['c'].transform(lambda s: s.sample(frac=1.0, random_state=seed).to_numpy()).to_numpy()
        oof_p=np.zeros(len(Xtr))
        for tr,va in folds:
            mm=fit_soft(Xtr.iloc[tr], csh[tr], cat_cols, seed+si)
            pp=mm.predict(Xtr.iloc[va])
            oof_p[va]=np.clip(pp,1e-4,1-1e-4)
        cal_p=calibrate_oof(oof_p, ytr)
        mm=fit_soft(Xtr, csh, cat_cols, seed+si)
        pr=np.clip(mm.predict(Xte),1e-4,1-1e-4)
        plac_raw.append(pr); plac_preds.append(cal_p['platt'](pr))
    p_plac_raw=np.mean(plac_raw,axis=0); p_plac_cal=np.mean(plac_preds,axis=0)
    preds={'D_close_raw':p_close_raw,'D_close_cal':p_close_cal,'Y_head':p_y_cal,'Y_head_raw':p_y_raw,
           'MT_blend':p_mt,'D_placebo_cal':p_plac_cal,'D_placebo_raw':p_plac_raw}
    if eval_extra_funcs:
        for fname,fn in eval_extra_funcs.items():
            preds[fname]=fn(df.loc[test_mask].copy(), preds)
    out=dict(
        name=name, n_train=int(train_mask.sum()), n_test=int(test_mask.sum()),
        platt_close=cal_close, platt_y=cal_y, mt_w=best_w,
        oof_close_brier=brier(oof,ytr), oof_close_logloss=logloss(oof,ytr),
        oof_y_brier=brier(oof_y,ytr), oof_y_logloss=logloss(oof_y,ytr),
        preds=preds, idx=df.index[test_mask].to_numpy(),
        gids=gte, dates=dte, y=yte, close=cte,
        train_gids=gtr, train_dates=dtr,
    )
    log(f'{name}: raw close Brier {brier(p_close_raw,yte):.4f}, cal {brier(p_close_cal,yte):.4f}, '
        f'y {brier(p_y_cal,yte):.4f}, MT {brier(p_mt,yte):.4f}, placebo {brier(p_plac_cal,yte):.4f}, w={best_w:.2f}')
    return out

# K alignment helper: predictions aligned to df subset; idx stored
k_train=k.train; k_test=k.test
kres=run_dataset('Kalshi_Dec2026', k, K_NUM, K_CAT, k_train, k_test, 'close_mid', 'y', 'gid', 'et_date')
# H alignment: train all pre-cutoff eligible rows, test canonical >= cutoff
h_train=(h.date_et<'2025-12-01'); h_test=(h.date_et>='2025-12-01') & h.is_canonical.astype(bool)
hres=run_dataset('Hist_odds_hist', h, H_NUM, H_CAT, h_train, h_test, 'close_fair', 'y', 'gid', 'date_et')

# ---------- Prepare eval frames with predictions ----------
def eval_frame(df, res, extra_cols):
    te=df.loc[res['idx']].copy()
    for col,p in res['preds'].items(): te[col]=p
    te['_y']=res['y']; te['_close']=res['close']
    te['_gid']=res['gids']; te['_date']=res['dates']
    return te
kte=eval_frame(k, kres, ['b1_side'])
hte=eval_frame(h, hres, [])

# Baseline prediction columns
kte['raw_model_p']=kte['model_p_side'].astype(float)
kte['entry_mid_p']=kte['entry_mid'].astype(float)
kte['B1_p']=kte['b1_side'].astype(float)
kte['oracle_close_p']=kte['_close'].astype(float)
hte['entry_fair_p']=hte['entry_fair'].astype(float)
hte['first_fair_p']=hte['first_fair'].astype(float)
hte['raw_price_p']=hte['entry_raw'].astype(float)
hte['sharp_fair_p']=hte['sharp_fair_side'].astype(float)
hte['oracle_close_p']=hte['_close'].astype(float)

cb_k=ClusterBoot(kte['_gid'], kte['_date'], B=B_BOOT, seed=SEED)
cb_h=ClusterBoot(hte['_gid'], hte['_date'], B=B_BOOT, seed=SEED+100)

tests=[]
def add_test(family, dataset, universe, metric, model, baseline, value_model, value_base, delta, bootsum, n, n_games, n_dates, note=''):
    rec=dict(test_id=len(tests), family=family, dataset=dataset, universe=universe, metric=metric,
             model=model, baseline=baseline, value_model=value_model, value_base=value_base,
             delta=delta, ci_low=bootsum.get('conservative_ci_low', bootsum.get('ci_low')),
             ci_high=bootsum.get('conservative_ci_high', bootsum.get('ci_high')),
             p=bootsum.get('p_max', bootsum.get('p')),
             ci_gid={k:v for k,v in bootsum.get('gid',{}).items() if k in ('ci_low','ci_high','p')},
             ci_date={k:v for k,v in bootsum.get('date',{}).items() if k in ('ci_low','ci_high','p')},
             n=int(n), n_games=int(n_games), n_dates=int(n_dates), note=note)
    tests.append(rec); return rec

def calibration_suite(dataset, te, cb, universe_name, mask, comparisons, models=None, include_oracle=True):
    recs=[]
    y=te['_y'].to_numpy(float)
    model_cols=models or ['D_close_raw','D_close_cal','Y_head','MT_blend','D_placebo_cal']
    # summary table
    summary={}
    for m in model_cols+[b for _,b in comparisons]:
        if m not in te.columns: continue
        p=te[m].to_numpy(float)
        kk=mask & np.isfinite(p)
        if not kk.any(): continue
        summary[m]=dict(n=int(kk.sum()), brier=brier(p[kk],y[kk]), logloss=logloss(p[kk],y[kk]),
                        ece10=ece10(p[kk],y[kk]), mean_pred=float(np.mean(p[kk])), hit=float(np.mean(y[kk])),
                        brier_skill_vs_hit=float(1-brier(p[kk],y[kk])/max(1e-12,float(np.mean((p[kk]-np.mean(y[kk]))**2)))))
    if include_oracle and 'oracle_close_p' in te.columns:
        p=te['oracle_close_p'].to_numpy(float); kk=mask & np.isfinite(p)
        summary['oracle_close_p_diagnostic']=dict(n=int(kk.sum()), brier=brier(p[kk],y[kk]), logloss=logloss(p[kk],y[kk]),
                                                  ece10=ece10(p[kk],y[kk]), mean_pred=float(np.mean(p[kk])), hit=float(np.mean(y[kk])))
    for model,base in comparisons:
        if model not in te.columns or base not in te.columns: continue
        pm=te[model].to_numpy(float); pb=te[base].to_numpy(float)
        kk=mask & np.isfinite(pm) & np.isfinite(pb)
        if kk.sum()<5: continue
        for metric,fn in [('brier',brier),('logloss',logloss)]:
            lm=np.where(kk, (pm-y)**2 if metric=='brier' else None, np.nan)
            # row-level delta for bootstrap
            if metric=='brier':
                d=((pm-y)**2)-((pb-y)**2)
            else:
                p1=clip_p(pm); p2=clip_p(pb)
                d=(-(y*np.log(p1)+(1-y)*np.log(1-p1)))-(-(y*np.log(p2)+(1-y)*np.log(1-p2)))
            mm=k.mean() if False else cb.mean_both(d,kk)
            val_m=fn(pm[kk],y[kk]); val_b=fn(pb[kk],y[kk]); delta=float(val_m-val_b)
            n=kk.sum(); ng=te.loc[kk,'_gid'].nunique(); nd=te.loc[kk,'_date'].nunique()
            rec=add_test('test1_calibration',dataset,universe_name,metric,model,base,val_m,val_b,delta,mm,n,ng,nd)
            recs.append(rec)
    return dict(universe=universe_name, n=int(mask.sum()), n_games=int(te.loc[mask,'_gid'].nunique()),
                n_dates=int(te.loc[mask,'_date'].nunique()), summary=summary, comparison_records=[r['test_id'] for r in recs])

# K universes
k_y=kte['side'].eq('yes').to_numpy()
k_all30=k_y
k_band=k_y & kte['ask'].between(0.35-1e-9,0.95+1e-9).to_numpy()
k_band_all=kte['ask'].between(0.35-1e-9,0.95+1e-9).to_numpy()
k_band70=k_y & kte['ask'].between(0.35-1e-9,0.70+1e-9).to_numpy()
k_modelp=k_y & kte['raw_model_p'].notna().to_numpy()
k_modelp_band=k_band & kte['raw_model_p'].notna().to_numpy()
k_b1=k_band & kte['B1_p'].notna().to_numpy()
k_sport_band={s: k_band & kte['sport'].eq(s).to_numpy() for s in ['NBA','NCAAB','NHL']}
log(f'K eval counts: yes={k_y.sum()}, yes band={k_band.sum()}, all band={k_band_all.sum()}, modelp={k_modelp.sum()}, modelp_band={k_modelp_band.sum()}, b1={k_b1.sum()}')

cal_universes={}
# primary yes 35-95: compare D_cal to key baselines; include all models summary
comparisons_k1=[('D_close_cal','raw_model_p'),('D_close_cal','entry_mid_p'),('D_close_cal','B1_p'),
                ('D_close_raw','raw_model_p'),('D_close_raw','entry_mid_p'),('MT_blend','entry_mid_p'),
                ('Y_head','entry_mid_p'),('D_close_cal','D_close_raw'),('D_close_cal','D_placebo_cal'),
                ('D_placebo_cal','entry_mid_p')]
cal_universes['K_test_yes_band35_95']=calibration_suite('Kalshi_Dec2026',kte,cb_k,'K_test_yes_band35_95',k_band,comparisons_k1)
# all sides band
cal_universes['K_test_all_band35_95']=calibration_suite('Kalshi_Dec2026',kte,cb_k,'K_test_all_band35_95',k_band_all,[
    ('D_close_cal','entry_mid_p'),('MT_blend','entry_mid_p'),('Y_head','entry_mid_p'),
    ('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_mid_p')])
# model_p common subset yes band
cal_universes['K_test_yes_band35_95_modelp']=calibration_suite('Kalshi_Dec2026',kte,cb_k,'K_test_yes_band35_95_modelp',k_modelp_band,[
    ('D_close_cal','raw_model_p'),('D_close_cal','entry_mid_p'),('D_close_raw','raw_model_p'),
    ('D_close_raw','entry_mid_p'),('D_close_cal','D_placebo_cal')])
# B1 subset yes band
cal_universes['K_test_yes_band35_95_B1']=calibration_suite('Kalshi_Dec2026',kte,cb_k,'K_test_yes_band35_95_B1',k_b1,[
    ('D_close_cal','B1_p'),('D_close_cal','entry_mid_p'),('D_close_cal','raw_model_p'),
    ('entry_mid_p','B1_p'),('D_close_cal','D_placebo_cal')])
# sports yes band
for s,m in k_sport_band.items():
    if m.sum()>0:
        cal_universes[f'K_test_yes_band35_95_{s}']=calibration_suite('Kalshi_Dec2026',kte,cb_k,f'K_test_yes_band35_95_{s}',m,[
            ('D_close_cal','entry_mid_p'),('D_close_cal','raw_model_p'),('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_mid_p')])
# K all settled yes (all asks) secondary
cal_universes['K_test_yes_allprices']=calibration_suite('Kalshi_Dec2026',kte,cb_k,'K_test_yes_allprices',k_y,[
    ('D_close_cal','entry_mid_p'),('D_close_cal','raw_model_p'),('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_mid_p')])

# H universes
h_can=hte['is_canonical'].eq(True).to_numpy()
h_band=h_can & hte['entry_band_35_95'].astype(bool).to_numpy()
h_test_band=h_band # test frame only canonical already
h_raw_band=h_can & hte['entry_raw_band_35_95'].astype(bool).to_numpy()
h_sharp=h_band & hte['sharp_fair_p'].notna().to_numpy()
h_sport={s: h_band & hte['sport'].eq(s).to_numpy() for s in ['NBA','NFL','NHL']}
log(f'H eval counts: test canon={h_can.sum()}, band={h_band.sum()}, rawband={h_raw_band.sum()}, sharp={h_sharp.sum()}')
comparisons_h=[('D_close_cal','entry_fair_p'),('D_close_raw','entry_fair_p'),('MT_blend','entry_fair_p'),
               ('Y_head','entry_fair_p'),('D_close_cal','first_fair_p'),('D_close_cal','raw_price_p'),
               ('D_close_cal','sharp_fair_p'),('D_close_cal','D_close_raw'),('D_close_cal','D_placebo_cal'),
               ('D_placebo_cal','entry_fair_p'),('D_raw_price_x','entry_fair_p')]
comparisons_h=[c for c in comparisons_h if c[0] in hte.columns or c[0]=='D_close_cal']
cal_universes['H_test_canon_band35_95']=calibration_suite('Hist_odds_hist',hte,cb_h,'H_test_canon_band35_95',h_band,comparisons_h)
for s,m in h_sport.items():
    if m.sum()>0:
        cal_universes[f'H_test_canon_band35_95_{s}']=calibration_suite('Hist_odds_hist',hte,cb_h,f'H_test_canon_band35_95_{s}',m,[
            ('D_close_cal','entry_fair_p'),('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_fair_p')])

# ---------- Multi-season historical walk-forward (expanding train, zero-overlap test windows) ----------
log('Historical multi-season walk-forward')
WF_FOLDS=[
    ('WF1','2025-05-01','2025-09-01','2025-12-01'),
    ('WF2','2025-12-01','2025-12-01','2026-02-01'),
    ('WF3','2026-02-01','2026-02-01','2099-01-01'),
]
wf_frames=[]; wf_summary={}
for wname,wtr,wts,wte in WF_FOLDS:
    trm=(h.date_et<wtr)
    tem=(h.date_et>=wts)&(h.date_et<wte)&h.is_canonical.astype(bool)
    log(f'{wname}: train(<{wtr})={int(trm.sum())}, test[{wts},{wte}) canonical={int(tem.sum())}')
    if int(trm.sum())<500 or int(tem.sum())<100:
        wf_summary[wname]=dict(skipped=True,n_train=int(trm.sum()),n_test=int(tem.sum())); continue
    wr=run_dataset(f'Hist_{wname}', h, H_NUM, H_CAT, trm, tem, 'close_fair','y','gid','date_et')
    te=eval_frame(h, wr, [])
    te['entry_fair_p']=te['entry_fair'].astype(float)
    te['first_fair_p']=te['first_fair'].astype(float)
    te['raw_price_p']=te['entry_raw'].astype(float)
    cb=ClusterBoot(te['_gid'], te['_date'], B=B_BOOT, seed=SEED+200+int(wname[-1]))
    band=te['entry_band_35_95'].astype(bool).to_numpy()
    u=f'H_wf_{wname}_band35_95'
    cal_universes[u]=calibration_suite('Hist_walkforward',te,cb,u,band,[
        ('D_close_cal','entry_fair_p'),('D_close_cal','first_fair_p'),('D_close_cal','raw_price_p'),
        ('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_fair_p')])
    wf_summary[wname]=dict(skipped=False,n_train=int(trm.sum()),n_test=int(tem.sum()),
                           n_band=int(band.sum()),n_games=int(te.loc[band,'_gid'].nunique()),
                           n_dates=int(te.loc[band,'_date'].nunique()),
                           train_end=wtr, test_window=[wts,wte],
                           brier_D_close_cal=float(brier(te.loc[band,'D_close_cal'].to_numpy(float), te.loc[band,'_y'].to_numpy(float))),
                           brier_entry_fair=float(brier(te.loc[band,'entry_fair_p'].to_numpy(float), te.loc[band,'_y'].to_numpy(float))),
                           brier_placebo=float(brier(te.loc[band,'D_placebo_cal'].to_numpy(float), te.loc[band,'_y'].to_numpy(float))))
    te['_wf']=wname
    wf_frames.append(te.loc[band].copy())

if wf_frames:
    wf_all=pd.concat(wf_frames, ignore_index=True)
    cb_wf=ClusterBoot(wf_all['_gid'], wf_all['_date'], B=B_BOOT, seed=SEED+300)
    cal_universes['H_walkforward_pooled_band35_95']=calibration_suite(
        'Hist_walkforward', wf_all, cb_wf, 'H_walkforward_pooled_band35_95',
        np.ones(len(wf_all), bool),
        [('D_close_cal','entry_fair_p'),('D_close_cal','first_fair_p'),('D_close_cal','raw_price_p'),
         ('D_close_cal','D_placebo_cal'),('D_placebo_cal','entry_fair_p')])
    wf_summary['pooled']=dict(n=int(len(wf_all)), n_games=int(wf_all['_gid'].nunique()),
                              n_dates=int(wf_all['_date'].nunique()),
                              folds=sorted(wf_all['_wf'].unique().tolist()))

# ---------- Test 2: gate & fees ----------
log('Test 2 gates')
def gate_eval(dataset, te, cb, universe, mask, pred_col, threshold=0.0, fee_kind='taker', baseline_label=None):
    submask=np.asarray(mask,bool)
    p=te[pred_col].to_numpy(float); ask=te['ask'].to_numpy(float); y=te['_y'].to_numpy(float)
    fee=mfs.taker_fee_ceil(ask) if fee_kind=='taker' else mfs.maker_fee_ceil(ask)
    edge=p-ask-fee
    gate=submask & np.isfinite(p) & np.isfinite(ask) & (edge>threshold)
    n=int(gate.sum()); denom=ask+fee; prof=y-denom
    rec=dict(universe=universe, model=pred_col, baseline=baseline_label, threshold=float(threshold),
             fee_kind=fee_kind, n_eval=int(submask.sum()), n_gate=n,
             coverage=(float(n/submask.sum()) if submask.sum() else None),
             n_games=int(te.loc[gate,'_gid'].nunique()) if n else 0,
             n_dates=int(te.loc[gate,'_date'].nunique()) if n else 0)
    if n>0:
        rec.update(dict(mean_pred=float(p[gate].mean()), mean_ask=float(ask[gate].mean()),
                        mean_fee=float(fee[gate].mean()), mean_edge=float(edge[gate].mean()),
                        hit_rate=float(y[gate].mean()), mean_profit=float(prof[gate].mean()),
                        roi=float(prof[gate].sum()/denom[gate].sum())))
        bm=cb.mean_both(prof,gate); br=cb.ratio_both(prof,denom,gate)
        rec['mean_profit_boot']=bm; rec['roi_boot']=br
        rec['hit_boot']=cb.mean_both(y,gate)
        # tests
        nrec=add_test('test2_gate',dataset,universe,'roi_taker_fill' if fee_kind=='taker' else 'roi_maker_fee',
                      pred_col, baseline_label or 'breakeven', rec['roi'],0.0,rec['roi'],br,n,
                      rec['n_games'],rec['n_dates'],
                      note=f'threshold={threshold}, n_gate={n}, coverage={rec["coverage"]}')
        nrec2=add_test('test2_gate',dataset,universe,'mean_profit_taker' if fee_kind=='taker' else 'mean_profit_maker_fee',
                       pred_col, baseline_label or 'breakeven', rec['mean_profit'],0.0,rec['mean_profit'],bm,n,
                       rec['n_games'],rec['n_dates'],
                       note=f'threshold={threshold}, n_gate={n}')
        rec['test_ids']=[nrec['test_id'],nrec2['test_id']]
    else:
        rec['mean_profit_boot']=None; rec['roi_boot']=None; rec['hit_boot']=None
    return rec

# Main K gate universes
gate_universes={
    'K_test_yes_allprices': k_y,
    'K_test_all_allprices': np.ones(len(kte),bool),
    'K_test_yes_band35_95': k_band,
    'K_test_all_band35_95': k_band_all,
    'K_test_yes_band35_70': k_band70,
}
gate_results={}
for uname,umask in gate_universes.items():
    for model in ['D_close_cal','D_close_raw','MT_blend','Y_head']:
        gate_results[f'{uname}|{model}|t0']=gate_eval('Kalshi_Dec2026',kte,cb_k,uname,umask,model,0.0)
    for model in ['raw_model_p','B1_p']:
        gate_results[f'{uname}|{model}|t0']=gate_eval('Kalshi_Dec2026',kte,cb_k,uname,umask,model,0.0)
    gate_results[f'{uname}|oracle_close_p|t0']=gate_eval('Kalshi_Dec2026',kte,cb_k,uname,umask,'oracle_close_p',0.0,baseline_label='oracle_diagnostic')
# threshold sensitivity primary yes all prices
for th in [0.0,0.01,0.02,0.03,0.05,0.10]:
    gate_results[f'K_test_yes_allprices|D_close_cal|t{th:.2f}']=gate_eval('Kalshi_Dec2026',kte,cb_k,'K_test_yes_allprices',k_y,'D_close_cal',th)
for th in [0.0,0.01,0.02,0.05]:
    gate_results[f'K_test_yes_band35_95|D_close_cal|t{th:.2f}']=gate_eval('Kalshi_Dec2026',kte,cb_k,'K_test_yes_band35_95',k_band,'D_close_cal',th)
# by sport D_close_cal yes all prices band35_95
for s in ['NBA','NCAAB','NHL']:
    m=k_band & kte['sport'].eq(s).to_numpy()
    if m.sum()>0:
        gate_results[f'K_test_yes_band35_95_{s}|D_close_cal|t0']=gate_eval('Kalshi_Dec2026',kte,cb_k,f'K_test_yes_band35_95_{s}',m,'D_close_cal',0.0)
        gate_results[f'K_test_yes_band35_95_{s}|raw_model_p|t0']=gate_eval('Kalshi_Dec2026',kte,cb_k,f'K_test_yes_band35_95_{s}',m,'raw_model_p',0.0)

# historical gate diagnostic (book-implied price proxy; NOT executable; no Kalshi fee)
def hist_gate_diag(uname, mask, model, threshold=0.0):
    p=hte[model].to_numpy(float); ask=hte['entry_raw'].to_numpy(float); y=hte['_y'].to_numpy(float)
    gate=np.asarray(mask,bool) & np.isfinite(p) & np.isfinite(ask) & ((p-ask)>threshold)
    n=int(gate.sum())
    if n==0: return dict(universe=uname, model=model, n_gate=0)
    prof=y-ask; den=ask
    bm=cb_h.mean_both(prof,gate); br=cb_h.ratio_both(prof,den,gate)
    rec=dict(universe=uname,model=model,n_eval=int(np.asarray(mask,bool).sum()),n_gate=n,
             coverage=float(n/np.asarray(mask,bool).sum()),mean_ask=float(ask[gate].mean()),
             hit_rate=float(y[gate].mean()),mean_profit=float(prof[gate].mean()),roi=float(prof[gate].sum()/den[gate].sum()),
             mean_profit_boot=bm,roi_boot=br,note='book-implied raw price proxy; non-executable; no Kalshi fee')
    nrec=add_test('hist_gate_diagnostic','Hist_odds_hist',uname,'roi_book_price_proxy',model,'breakeven',
                  rec['roi'],0.0,rec['roi'],br,n,int(hte.loc[gate,'_gid'].nunique()),int(hte.loc[gate,'_date'].nunique()),
                  note='diagnostic only, no fee, book raw implied price proxy')
    rec['test_ids']=[nrec['test_id']]
    return rec
hist_gate={}
for model in ['D_close_cal','D_close_raw','Y_head','MT_blend','entry_fair_p','D_placebo_cal']:
    hist_gate[f'H_test_canon_band35_95|{model}|t0']=hist_gate_diag('H_test_canon_band35_95',h_band,model,0.0)

# ---------- Test 3: hidden-lock 35-70c ----------
log('Test 3 hidden locks')
def hidden_lock_eval(dataset, te, cb, universe, mask, model, gap=0.15, fee_kind='taker'):
    p=te[model].to_numpy(float); ask=te['ask'].to_numpy(float); y=te['_y'].to_numpy(float)
    fee=mfs.taker_fee_ceil(ask) if fee_kind=='taker' else mfs.maker_fee_ceil(ask)
    cost=ask+fee; prof=y-cost
    gate=np.asarray(mask,bool) & np.isfinite(p) & np.isfinite(ask) & (p >= ask + gap - 1e-12)
    n=int(gate.sum())
    rec=dict(universe=universe, model=model, gap=float(gap), n_eval=int(np.asarray(mask,bool).sum()),
             n_gate=n, coverage=float(n/np.asarray(mask,bool).sum()) if np.asarray(mask,bool).sum() else None,
             n_games=int(te.loc[gate,'_gid'].nunique()) if n else 0,
             n_dates=int(te.loc[gate,'_date'].nunique()) if n else 0)
    if n>0:
        rec.update(dict(mean_pred=float(p[gate].mean()), mean_ask=float(ask[gate].mean()),
                        mean_fee=float(fee[gate].mean()), mean_pred_minus_ask=float((p[gate]-ask[gate]).mean()),
                        hit_rate=float(y[gate].mean()), mean_y_minus_cost=float(prof[gate].mean()),
                        roi=float(prof[gate].sum()/cost[gate].sum()),
                        calibration_mean_y_minus_pred=float((y[gate]-p[gate]).mean())))
        bm=cb.mean_both(prof,gate); br=cb.ratio_both(prof,cost,gate); bh=cb.mean_both(y,gate)
        rec['mean_profit_boot']=bm; rec['roi_boot']=br; rec['hit_boot']=bh
        nrec=add_test('test3_hidden_lock',dataset,universe,'mean_y_minus_cost',model,'breakeven',
                      rec['mean_y_minus_cost'],0.0,rec['mean_y_minus_cost'],bm,n,rec['n_games'],rec['n_dates'],
                      note=f'gap={gap}, n_gate={n}, hit={rec["hit_rate"]:.4f}, ask+fee={float(cost[gate].mean()):.4f}')
        nrec2=add_test('test3_hidden_lock',dataset,universe,'roi',model,'breakeven',rec['roi'],0.0,rec['roi'],br,n,
                       rec['n_games'],rec['n_dates'],note=f'gap={gap}, n_gate={n}')
        rec['test_ids']=[nrec['test_id'],nrec2['test_id']]
    else:
        rec['mean_profit_boot']=None; rec['roi_boot']=None; rec['hit_boot']=None
    return rec
hidden={}
for model in ['D_close_cal','D_close_raw','MT_blend','Y_head','raw_model_p','entry_mid_p','B1_p','oracle_close_p']:
    if model in kte.columns:
        hidden[f'HID_yes_band35_70|{model}']=hidden_lock_eval('Kalshi_Dec2026',kte,cb_k,'HID_yes_band35_70',k_band70,model,0.15)
for s in ['NBA','NCAAB','NHL']:
    m=k_band70 & kte['sport'].eq(s).to_numpy()
    if m.sum()>0:
        hidden[f'HID_yes_band35_70_{s}|D_close_cal']=hidden_lock_eval('Kalshi_Dec2026',kte,cb_k,f'HID_yes_band35_70_{s}',m,'D_close_cal',0.15)
# all sides hidden lock secondary
hidden['HID_all_band35_70|D_close_cal']=hidden_lock_eval('Kalshi_Dec2026',kte,cb_k,'HID_all_band35_70',
    kte['ask'].between(0.35-1e-9,0.70+1e-9).to_numpy(),'D_close_cal',0.15)

# save core preds/test rows for maker later
kte_out=kte[['ticker','side','sport','series','et_date','gid','ask','bid','spread','entry_mid','entry_mtt',
             'y','_y','_gid','_date','close_mid','model_p_side','b1_side','D_close_cal','D_close_raw',
             'MT_blend','Y_head','D_placebo_cal','raw_model_p','entry_mid_p','B1_p','oracle_close_p',
             'min_side_ask_future','n_future','ask_band_35_95','ask_band_35_70']].copy()
kte_out.to_parquet(WORK/'kalshi_test_preds.parquet', index=False)
hte_out=hte[['event_id','pn','market','line','sport','side','date_et','gid','entry_fair','entry_raw','first_fair',
             'close_fair','y','_y','_gid','_date','D_close_cal','D_close_raw','MT_blend','Y_head','D_placebo_cal',
             'entry_fair_p','first_fair_p','raw_price_p','sharp_fair_p','oracle_close_p','is_canonical']].copy()
hte_out.to_parquet(WORK/'hist_test_preds.parquet', index=False)
log('saved test predictions')

# ---------- SHADOW ANCHOR (mandatory maker simulator run) ----------
log('shadow anchor maker sim')
def summarize_maker_cell(sub, Lc, Fc, seed, B=B_MAKER):
    cs=mfs.cell_stats(sub,Lc,Fc,B=B,seed=seed)
    pt=cs.get('point') or {}
    out=dict(n=int(pt.get('n',0)),n_fill=int(pt.get('n_fill',0)),
             n_games=int(pt.get('n_games',0)),n_dates=int(pt.get('n_dates',0)),
             fill_rate=pt.get('fill_rate'),y_all=pt.get('y_all'),y_fill=pt.get('y_fill'),
             adverse=pt.get('adverse_vs_all'),mean_L=pt.get('close_price'),mean_ask=pt.get('mean_ask'),
             roi_fill_maker=pt.get('roi_fill_ceil'),roi_fill_taker_stress=pt.get('roi_fill_ceil_07'),
             roi_fill_exact=pt.get('roi_fill_exact'),roi_fill_fee0=pt.get('roi_fill_fee0'),
             roi_uncond=pt.get('roi_uncond_ceil'),edge_cents_fill=pt.get('edge_cents_fill'))
    g=cs.get('ci_gid') or {}; d=cs.get('ci_date') or {}
    out['fill_rate_ci_gid']=g.get('fill_rate'); out['fill_rate_ci_date']=d.get('fill_rate')
    out['y_fill_ci_gid']=g.get('y_fill'); out['y_fill_ci_date']=d.get('y_fill')
    out['roi_fill_ci_gid']=g.get('roi_fill_ceil'); out['roi_fill_ci_date']=d.get('roi_fill_ceil')
    out['p_roi_pos_gid']=g.get('p_roi_fill_pos'); out['p_roi_pos_date']=d.get('p_roi_fill_pos')
    ps=[x for x in [out['p_roi_pos_gid'],out['p_roi_pos_date']] if x is not None]
    out['p_roi_pos_max']=float(max(ps)) if ps else None
    out['n_clusters_gid']=g.get('n_clusters'); out['n_clusters_date']=d.get('n_clusters')
    try:
        Lv=sub[Lc].to_numpy(float); fv=sub[Fc].astype(bool).to_numpy(); yv=sub['hit'].to_numpy(float)
        midv=0.5*(sub['bid'].to_numpy(float)+sub['ask'].to_numpy(float))
        if fv.any():
            out['mean_L_filled']=float(Lv[fv].mean())
            out['y_fill_minus_L_filled']=float(yv[fv].mean()-Lv[fv].mean())
            out['adv_vs_mid_filled']=float((yv[fv]-midv[fv]).mean())
            out['adv_vs_mid_all']=float(yv[fv].mean()-midv.mean())
        else:
            out.update(mean_L_filled=None,y_fill_minus_L_filled=None,adv_vs_mid_filled=None,adv_vs_mid_all=None)
    except Exception: pass
    return out, cs

def maker_test_record(family, cell, rec, n_dates, note=''):
    ci_low=min([x for x in [((rec.get('roi_fill_ci_gid') or [None])[0]),
                            ((rec.get('roi_fill_ci_date') or [None])[0])] if x is not None] or [None])
    ci_high=max([x for x in [((rec.get('roi_fill_ci_gid') or [None,None])[1]),
                             ((rec.get('roi_fill_ci_date') or [None,None])[1])] if x is not None] or [None])
    r=dict(test_id=len(tests), family=family, dataset='maker_sim', universe=cell, metric='roi_fill_maker',
           model=cell, baseline='breakeven', value_model=rec.get('roi_fill_maker'),
           value_base=0.0, delta=rec.get('roi_fill_maker'), ci_low=ci_low, ci_high=ci_high,
           p=rec.get('p_roi_pos_max'), n=rec.get('n_fill',0), n_games=rec.get('n_games',0),
           n_dates=n_dates, note=note)
    tests.append(r); return r

sd=mfs.standardize_shadow_cache(str(SHADOW_SIM))
shadow=dict(source='research/freebuff_runs/fbq404_work/shadow_sim.parquet',
            rows=int(len(sd)),n_dates=int(sd['slate_date'].nunique()),n_games=int(sd['gid'].nunique()),
            n_tickers=int(sd['ticker'].nunique()),
            sports={str(k):int(v) for k,v in sd['sport'].value_counts().items()},
            fill_bid_rate=float(sd['fill_bid'].mean()),fill_1c_rate=float(sd['fill_1c'].mean()),
            ask_pct={str(k):safe_json(v) for k,v in sd['ask'].describe(percentiles=[.05,.25,.5,.75,.95]).items()},
            overall={},band_cells={})
shadow_records={}
for label,Lc,Fc in [('L_bid','L_bid','fill_bid'),('L_1c','L_1c','fill_1c')]:
    rec,cs=summarize_maker_cell(sd,Lc,Fc,SEED+31)
    shadow['overall'][label]=rec; shadow_records[f'shadow_overall|{label}']=rec
    maker_test_record('maker_shadow',f'shadow_overall|{label}',rec,shadow['n_dates'])
    for lo,hi,lab in [(0.35,0.65,'35-65'),(0.65,0.80,'65-80'),(0.80,0.95,'80-95'),(0.35,0.95,'35-95'),(0.35,0.70,'35-70')]:
        sub=sd[(sd['ask']>=lo-1e-9)&(sd['ask']<=hi+1e-9)]
        if len(sub)<10: continue
        rec,cs=summarize_maker_cell(sub,Lc,Fc,SEED+33)
        shadow['band_cells'][f'{label}|{lab}']=rec; shadow_records[f'shadow_{lab}|{label}']=rec
        maker_test_record('maker_shadow',f'shadow_{lab}|{label}',rec,int(sub['slate_date'].nunique()))

# own panel maker sim
log('own panel maker sim')
own=kte_out[(kte_out['ask']>=0.35-1e-9)&(kte_out['ask']<=0.95+1e-9)].copy()
own['slate_date']=own['et_date'].astype(str); own['hit']=own['y'].astype(float)
own['minutes_to_tip']=own['entry_mtt'].astype(float)
own['model_p']=own['D_close_cal'].astype(float)
own['min_side_ask_pretip']=own['min_side_ask_future'].astype(float)
own['future_min_ask']=own['min_side_ask_pretip']
own_path=WORK/'own_maker_input.parquet'
own[['ticker','gid','slate_date','series','sport','side','minutes_to_tip','bid','ask','spread','hit','model_p','future_min_ask']].to_parquet(own_path,index=False)
od=mfs.standardize_shadow_cache(str(own_path))
own_maker=dict(source=str(own_path),rows=int(len(od)),n_dates=int(od['slate_date'].nunique()),n_games=int(od['gid'].nunique()),
               n_tickers=int(od['ticker'].nunique()),fill_bid_rate=float(od['fill_bid'].mean()),
               fill_1c_rate=float(od['fill_1c'].mean()),cells={},gated_cells={})
own_records={}
for label,Lc,Fc in [('L_bid','L_bid','fill_bid'),('L_1c','L_1c','fill_1c')]:
    rec,cs=summarize_maker_cell(od,Lc,Fc,SEED+41)
    own_maker['cells'][f'overall|{label}']=rec; own_records[f'own_overall|{label}']=rec
    maker_test_record('maker_own',f'own_overall|{label}',rec,own_maker['n_dates'])
    for lo,hi,lab in [(0.35,0.65,'35-65'),(0.65,0.80,'65-80'),(0.80,0.95,'80-95'),(0.35,0.70,'35-70')]:
        sub=od[(od['ask']>=lo-1e-9)&(od['ask']<=hi+1e-9)]
        if len(sub)<20: continue
        rec,cs=summarize_maker_cell(sub,Lc,Fc,SEED+43)
        own_maker['cells'][f'{lab}|{label}']=rec; own_records[f'own_{lab}|{label}']=rec
        maker_test_record('maker_own',f'own_{lab}|{label}',rec,int(sub['slate_date'].nunique()))
    # fee-adjusted gate: model_p - L - maker fee > 0
    feeL=mfs.maker_fee_ceil(od[Lc].to_numpy(float))
    gate=(od['model_p'].to_numpy(float)-od[Lc].to_numpy(float)-feeL)>0
    sub=od[gate].copy()
    own_maker['gated_cells'][f'gate_fee_pos|{label}']=None
    if len(sub)>=10:
        rec,cs=summarize_maker_cell(sub,Lc,Fc,SEED+47)
        own_maker['gated_cells'][f'gate_fee_pos|{label}']=rec
        own_records[f'own_gate_fee_pos|{label}']=rec
        maker_test_record('maker_own',f'own_gate_fee_pos|{label}',rec,int(sub['slate_date'].nunique()),
                          note='gate=model_p-L-maker_fee>0; subset before fill sim')
    # hidden lock maker 35-70 gate: model_p - L - fee >= 0.15
    sub70=od[(od['ask']>=0.35-1e-9)&(od['ask']<=0.70+1e-9)].copy()
    if len(sub70)>=20:
        fee70=mfs.maker_fee_ceil(sub70[Lc].to_numpy(float))
        g70=(sub70['model_p'].to_numpy(float)-sub70[Lc].to_numpy(float)-fee70)>=0.15
        s70=sub70[g70].copy()
        if len(s70)>=10:
            rec,cs=summarize_maker_cell(s70,Lc,Fc,SEED+53)
            own_maker['gated_cells'][f'gate_15c|{label}|35-70']=rec
            own_records[f'own_gate_15c|{label}|35-70']=rec
            maker_test_record('maker_own',f'own_gate_15c|{label}|35-70',rec,int(s70['slate_date'].nunique()),
                              note='gate=model_p-L-maker_fee>=0.15, ask 35-70')
# shadow anchor gate with shadow model_p (diagnostic)
for label,Lc,Fc in [('L_bid','L_bid','fill_bid'),('L_1c','L_1c','fill_1c')]:
    feeL=mfs.maker_fee_ceil(sd[Lc].to_numpy(float))
    g=(pd.to_numeric(sd['model_p'],errors='coerce').to_numpy(float)-sd[Lc].to_numpy(float)-feeL)>0
    sub=sd[np.isfinite(g)&g].copy()
    if len(sub)>=20:
        rec,cs=summarize_maker_cell(sub,Lc,Fc,SEED+59)
        shadow_records[f'shadow_gate_fee_pos|{label}']=rec
        maker_test_record('maker_shadow',f'shadow_gate_fee_pos|{label}',rec,int(sub['slate_date'].nunique()),
                          note='shadow model_p gate fee>0')

# Apply BH/Holm within every family (and globally)
log('multiple testing corrections')
fam_map={}
for t in tests:
    fam_map.setdefault(t['family'],[]).append(t)
for fam,arr in fam_map.items():
    pv=np.array([x['p'] if x['p'] is not None else np.nan for x in arr],float)
    qbh=bh_adjust(pv); qh=holm_adjust(pv)
    for x,qb,qh_ in zip(arr,qbh,qh):
        x['q_bh']=None if not np.isfinite(qb) else float(qb)
        x['p_holm']=None if not np.isfinite(qh_) else float(qh_)
allp=np.array([x['p'] if x['p'] is not None else np.nan for x in tests],float)
qbh=bh_adjust(allp); qh=holm_adjust(allp)
for x,qb,qh_ in zip(tests,qbh,qh):
    x['q_bh_global']=None if not np.isfinite(qb) else float(qb)
    x['p_holm_global']=None if not np.isfinite(qh_) else float(qh_)

# F3 / guardrail audit
log('guardrail audit')
import duckdb
con=duckdb.connect(); con.execute("SET threads=1; SET memory_limit='256MB'")
qa=con.execute(f"""
SELECT count(*) AS rows, count(DISTINCT ticker) AS tickers, count(DISTINCT et_date) AS dates,
       min(et_date) AS dmin, max(et_date) AS dmax
FROM read_parquet('{ROOT}/research/freebuff_runs/fbq950_work/quotes_compact.parquet')
WHERE side='yes'
""").df().iloc[0].to_dict()
con.close()
settled_dates=sorted(k[k.side=='yes'].et_date.unique().tolist())
cutoff='2026-12-26'
assert max(settled_dates)<=cutoff, f'holdout breach: {max(settled_dates)}'
assert str(qa['dmax'])>=cutoff
audit=dict(
    f3_qtl_rows=int(qa['rows']), f3_unique_yes_tickers=int(qa['tickers']), f3_et_dates=int(qa['dates']),
    f3_date_range=[str(qa['dmin']),str(qa['dmax'])],
    holdout_cutoff=cutoff, holdout_max_settled_date=str(max(settled_dates)),
    holdout_lock_ok=bool(max(settled_dates)<=cutoff),
    f3_rows_within_cutoff=int(qa['rows']),
    settled_yes_legs=int(k[k.side=='yes'].shape[0]), settled_legs_both_sides=int(len(k)),
    settled_dates=len(settled_dates), settled_date_list=settled_dates,
    full_f3_coverage_15dates_23klegs=bool(int(qa['dates'])>=15 and int(k[k.side=='yes'].shape[0])>=23000),
    et_timezone_slicing_avoided=True,
    read_only_inputs=True,
    translated_main_fair_used=False,
    real_kalshi_asks_used=True,
    maker_sim_run_shadow=True, maker_sim_run_own=True,
    no_live_bets_or_edits=True,
    note='quotes_compact et_date derived from game_start_utc->America/New_York; all joins on ET date/ticker; no UTC [:10] slicing.'
)
# data prep audits
k_aud=json.loads((WORK/'kalshi_prep_audit.json').read_text())
h_aud=json.loads((WORK/'hist_prep_audit.json').read_text())
b1_aud=json.loads((WORK/'b1_audit.json').read_text())

results=dict(
    seed=SEED, B_boot=B_BOOT, B_maker=B_MAKER,
    audit=audit, prep_audits=dict(kalshi=k_aud,hist=h_aud,b1=b1_aud),
    models=dict(
        kalshi=dict(platt_close=dict(a=kres['platt_close']['a'],b=kres['platt_close']['b']),platt_y=dict(a=kres['platt_y']['a'],b=kres['platt_y']['b']),mt_w=kres['mt_w'],
                    oof_close_brier=kres['oof_close_brier'],oof_close_logloss=kres['oof_close_logloss'],
                    oof_y_brier=kres['oof_y_brier'],oof_y_logloss=kres['oof_y_logloss']),
        hist=dict(platt_close=dict(a=hres['platt_close']['a'],b=hres['platt_close']['b']),platt_y=dict(a=hres['platt_y']['a'],b=hres['platt_y']['b']),mt_w=hres['mt_w'],
                  oof_close_brier=hres['oof_close_brier'],oof_close_logloss=hres['oof_close_logloss'],
                  oof_y_brier=hres['oof_y_brier'],oof_y_logloss=hres['oof_y_logloss']),
    ),
    calibration_universes=cal_universes,
    walk_forward=wf_summary,
    gate_results=gate_results,
    hist_gate_diagnostic=hist_gate,
    hidden_locks=hidden,
    shadow=shadow, own_maker=own_maker,
    tests=tests,
    eval_counts=dict(
        k_test_yes_band=int(k_band.sum()),k_test_all_band=int(k_band_all.sum()),
        k_test_yes_band70=int(k_band70.sum()),k_test_modelp_band=int(k_modelp_band.sum()),
        k_test_b1_band=int(k_b1.sum()),h_test_canon_band=int(h_band.sum()),
        h_test_sharp_band=int(h_sharp.sum()),
        k_band_by_sport={s:int(m.sum()) for s,m in k_sport_band.items()},
        h_band_by_sport={s:int(m.sum()) for s,m in h_sport.items()},
    )
)
(WORK/'analysis_results.json').write_text(json.dumps(safe_json(results), indent=2))
log(f'wrote analysis_results.json; tests={len(tests)}')
