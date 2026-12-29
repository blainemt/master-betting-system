import json, math, time, re, unicodedata, sqlite3
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd, duckdb
from scipy.special import expit, logit
from scipy.stats import norm, nbinom

T0=time.time()
ROOT=Path('/workspace/master-betting')
HERE=ROOT/'research/freebuff_runs'
ET=ZoneInfo('America/New_York')
SPREAD_MAX=0.05
NOV_EXCL={'11-28','11-29'}

def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)
def norm_name(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s).replace('  ',' ')

def load_nba_hist():
    con=duckdb.connect()
    base=con.execute(f"""SELECT gid,pid,date_et,season,stat,player,posg_pf,line,nv_over,po,pu,actual,min,
        mean_stat,sd_stat,min_mean,p_min_lt24,min_sd,starter_pf,blowout_sens,b2b,rest_days,n_prior
        FROM read_parquet('{HERE}/fs_nba_base.parquet')""").fetchdf()
    con.close()
    base['date']=base['date_et'].astype(str).str[:10]
    base['player_norm']=base['player'].map(norm_name)
    base['market_code']=base['stat'].astype(str)
    for c in ['line','nv_over','po','pu','actual','min','mean_stat','sd_stat','min_mean','p_min_lt24','min_sd','starter_pf','blowout_sens','b2b','rest_days','n_prior']:
        base[c]=pd.to_numeric(base[c],errors='coerce')
    base=base[base['actual'].notna()&base['line'].notna()&base['nv_over'].between(1e-4,1-1e-4)&base['po'].between(1e-4,1-1e-4)&(base['min'].fillna(1)>0)].copy()
    base=base[~base['date'].str.slice(5,10).isin(NOV_EXCL)].copy()
    base=base[(base['po']-base['nv_over']).abs()>1e-9].copy()
    base['spread_proxy']=(base['po']-base['nv_over']).abs()
    base=base[base['spread_proxy']<=SPREAD_MAX].copy()
    base['position']=base['posg_pf'].fillna('U').astype(str)
    base['fair']=base['nv_over']; base['ask']=base['po']; base['hit']=(base['actual']>base['line']).astype(int)
    base['main_line']=base['line']; base['p_main']=base['nv_over']; base['is_main']=True; base['alt_dist']=0.0
    base['source']='nba_base_consensus_main'; base['player']=base['player_norm']
    cols=['season','date','gid','pid','player','market_code','position','line','actual','hit','fair','ask','is_main','main_line','p_main','alt_dist','mean_stat','sd_stat','min','min_mean','p_min_lt24','min_sd','starter_pf','blowout_sens','b2b','rest_days','n_prior','posg_pf']
    base_main=base[cols].copy()
    # odds_hist
    sq=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
    raw=pd.read_sql_query("SELECT event_id,commence_time,book,market,player,line,over_price,under_price,snapshot_ts FROM prop_lines WHERE sport='basketball_nba'", sq)
    sq.close()
    raw['ct']=pd.to_datetime(raw['commence_time'],utc=True,errors='coerce')
    raw['st']=pd.to_datetime(raw['snapshot_ts'],utc=True,errors='coerce')
    raw['line']=pd.to_numeric(raw['line'],errors='coerce')
    raw=raw[raw['ct'].notna()&raw['st'].notna()&raw['line'].notna()&(raw['st']<raw['ct'])].copy()
    raw=raw.sort_values('st').groupby(['event_id','player','market','line','book'],as_index=False).tail(1)
    op=pd.to_numeric(raw['over_price'],errors='coerce'); up=pd.to_numeric(raw['under_price'],errors='coerce')
    dec_o=np.where(op>0,op/100+1,100/np.abs(op)+1); dec_u=np.where(up>0,up/100+1,100/np.abs(up)+1)
    po=1/dec_o; pu=1/dec_u; raw['nv_over']=po/(po+pu); raw['raw_over']=po
    g=raw.groupby(['event_id','player','market','line']).agg(nbooks=('book','nunique'),fair=('nv_over','median'),raw_over=('raw_over','median')).reset_index()
    g['vig_half']=g['raw_over']-g['fair']
    ev_ct=raw.groupby('event_id')['ct'].first()
    g['ct']=g['event_id'].map(ev_ct); g['date']=g['ct'].dt.tz_convert(ET).dt.strftime('%Y-%m-%d')
    g=g[(g['nbooks']>=2)&g['fair'].between(1e-4,1-1e-4)&(g['vig_half']<=SPREAD_MAX)].copy()
    g['player_norm']=g['player'].map(norm_name)
    g['market_code']=g['market'].map({'player_points':'pts','player_rebounds':'reb','player_assists':'ast','player_threes':'tpm'})
    g=g[g.market_code.notna()]
    bkey=base[['date','player_norm','market_code','gid','pid','season','position','posg_pf','actual','line','nv_over','mean_stat','sd_stat','min_mean','p_min_lt24','min_sd','starter_pf','blowout_sens','b2b','rest_days','n_prior']].drop_duplicates(['date','player_norm','market_code']).rename(columns={'line':'main_line','nv_over':'p_main'})
    m=g.merge(bkey,on=['date','player_norm','market_code'],how='inner')
    alt=m[(m['line']-m['main_line']).abs()>1e-6].copy()
    alt=alt.sort_values(['gid','market_code','line','nbooks'],ascending=[True,True,True,False]).drop_duplicates(['gid','market_code','line'],keep='first')
    alt['source']='odds_hist_consensus_alt'; alt['player']=alt['player_norm']
    alt['hit']=(alt['actual']>alt['line']).astype(int); alt['ask']=alt['raw_over']; alt['spread_proxy']=alt['vig_half']
    alt['alt_dist']=(alt['line']-alt['main_line']).abs(); alt['is_main']=False; alt['fair']=alt['fair'].astype(float)
    alt['p_main']=alt['p_main'].astype(float)
    alt['min']=np.nan
    out=pd.concat([base_main,alt[cols]],ignore_index=True)
    log(f'nba hist rows {len(out)} main {int(out.is_main.sum())} alt {int((~out.is_main).sum())}')
    return out

# NBA minutes mixture fit
MIN_FEATS=['p_min_lt24','min_mean','starter_pf','blowout_sens','b2b','rest_days']
def prep_min_X(d):
    X=d[MIN_FEATS].apply(pd.to_numeric,errors='coerce').copy()
    pg=d['posg_pf'].fillna('U').astype(str)
    for p in ['G','F','C']: X['posg_'+p]=(pg==p).astype(float)
    return X
def fit_minutes_mix(d, iters=50, l2=1e-2, sdmax=0.30):
    d=d.copy()
    d=d[(d['min'].fillna(0)>0)&d['min_mean'].notna()&(d['min_mean']>0)]
    X=prep_min_X(d); mu=X.mean(); sd=X.std().replace(0,1)
    Xi=X.fillna(X.median(numeric_only=True)); Xs=((Xi-mu)/sd).to_numpy(float); Xs=np.column_stack([np.ones(len(Xs)),Xs])
    lr=np.log(np.clip(d['min'].to_numpy(float)/d['min_mean'].to_numpy(float),0.05,2.5))
    b=np.zeros(Xs.shape[1]); mus,mul=np.log(0.72),np.log(1.04); sds,sdl=0.22,0.20
    for it in range(iters):
        w=expit(Xs@b)
        ls=norm.logpdf(lr,mus,sds)+np.log(np.clip(w,1e-9,1-1e-9))
        ln=norm.logpdf(lr,mul,sdl)+np.log(np.clip(1-w,1e-9,1-1e-9))
        mx=np.maximum(ls,ln); ps=np.exp(ls-mx); pn=np.exp(ln-mx); resp=ps/(ps+pn)
        ws=resp.sum(); wn=(1-resp).sum()
        mus=np.clip(np.sum(resp*lr)/max(ws,1e-9),np.log(0.4),np.log(0.85))
        mul=np.clip(np.sum((1-resp)*lr)/max(wn,1e-9),np.log(0.95),np.log(1.20))
        sds=float(np.clip(np.sqrt(np.sum(resp*(lr-mus)**2)/max(ws,1e-9)),0.08,sdmax))
        sdl=float(np.clip(np.sqrt(np.sum((1-resp)*(lr-mul)**2)/max(wn,1e-9)),0.08,sdmax))
        for _ in range(10):
            p=expit(Xs@b)
            g=Xs.T@(resp-p)-l2*np.r_[0,b[1:]]
            W=p*(1-p); H=(Xs.T*W)@Xs+l2*np.diag(np.r_[0,np.ones(len(b)-1)])
            try: step=np.linalg.solve(H,g)
            except Exception: break
            b=b+step
            if np.max(np.abs(step))<1e-6: break
    return {'mu':mu.to_numpy(float),'sd':sd.to_numpy(float),'med':Xi.median(numeric_only=True).to_numpy(float),'b':b,
            'r_short':float(np.exp(mus)),'r_norm':float(np.exp(mul)),'sd_short':sds,'sd_norm':sdl}
def apply_minutes_w(d, m):
    X=prep_min_X(d); Xi=X.fillna(pd.Series(m['med'],index=X.columns))
    Xs=((Xi-m['mu'])/m['sd']).to_numpy(float); Xs=np.column_stack([np.ones(len(Xs)),Xs])
    return expit(Xs@m['b'])

def nb2_sf(x, mu, r):
    k=np.floor(np.asarray(x,float)+1e-6)+1.0
    mu=np.clip(np.asarray(mu,float),1e-4,1e5); r=np.maximum(np.asarray(r,float),0.2)
    out=np.where(k<=0,1.0, nbinom.sf(k-1, r, r/(r+mu)))
    return np.clip(out,1e-9,1-1e-9)

def mix_anchor(x, Lm, pm, mu_s, mu_n, r, w):
    x=np.asarray(x,float); Lm=np.asarray(Lm,float); pm=np.clip(np.asarray(pm,float),1e-6,1-1e-6)
    w=np.clip(np.asarray(w,float),1e-6,1-1e-6)
    mu_s=np.clip(np.asarray(mu_s,float),0.05,1e4); mu_n=np.clip(np.asarray(mu_n,float),0.05,1e4); r=np.maximum(np.asarray(r,float),0.2)
    def S(xx):
        return w*nb2_sf(xx,mu_s,r)+(1-w)*nb2_sf(xx,mu_n,r)
    sd=np.sqrt(np.maximum(mu_n + mu_n**2/r, 1.0))
    lo=np.minimum(mu_s,mu_n)-8*sd-10
    hi=np.maximum(mu_s,mu_n)+12*sd+20
    for _ in range(55):
        mid=0.5*(lo+hi)
        sm=S(mid)
        gt=sm>pm
        lo=np.where(gt,mid,lo); hi=np.where(gt,hi,mid)
    x0=0.5*(lo+hi)
    p=S(x-Lm+x0)
    return np.clip(p,1e-6,1-1e-6)
def gauss_anchor(x,Lm,pm,s):
    x=np.asarray(x,float); Lm=np.asarray(Lm,float); pm=np.clip(np.asarray(pm,float),1e-6,1-1e-6); s=np.maximum(np.asarray(s,float),1e-3)
    a=Lm-s*norm.ppf(1-pm)
    return np.clip(norm.sf((x-a)/s),1e-6,1-1e-6)
def nb2_anchor(x,Lm,pm,r):
    x=np.asarray(x,float); Lm=np.asarray(Lm,float); pm=np.clip(np.asarray(pm,float),1e-6,1-1e-6); r=np.maximum(np.asarray(r,float),0.2)
    kL=np.floor(Lm+1e-6)+1.0
    lo=np.full(len(x),0.01); hi=np.maximum(5000.0, 80.0*(np.abs(Lm)+10))
    for _ in range(60):
        mid=0.5*(lo+hi)
        surv=nbinom.sf(kL-1,r,r/(r+mid))
        up=surv>pm
        lo=np.where(up,lo,mid); hi=np.where(up,mid,hi)
    mu=np.clip(0.5*(lo+hi),1e-2,1e5)
    return nb2_sf(x,mu,r)

if __name__=='__main__':
    hist=load_nba_hist()
    main=hist[hist.is_main].drop_duplicates(['gid','pid','market_code']).copy()
    # fit mix params on train 2023-24+2024-25 using dedup base main rows (min actual)
    u=main[['gid','pid','season','date','min','min_mean','p_min_lt24','min_sd','starter_pf','posg_pf','blowout_sens','b2b','rest_days','mean_stat','sd_stat','n_prior']].drop_duplicates(['gid','pid']).copy()
    tr=u[u.season.isin(['2023-24','2024-25'])]
    mm=fit_minutes_mix(tr)
    print('minutes mix', {k:mm[k] for k in ['r_short','r_norm','sd_short','sd_norm']}, 'b',np.round(mm['b'],2))
    # dispersion r per market role from train dedup rows
    train_m=main[main.season.isin(['2023-24','2024-25'])].drop_duplicates(['gid','pid','market_code']).copy()
    rmap={}; cv2map={}
    for (mk,pos),g in train_m.groupby(['market_code','position']):
        y=g.actual.to_numpy(float); mu=g.mean_stat.fillna(y.mean()).to_numpy(float)
        denom=np.sum(np.maximum((y-mu)**2 - mu,0)) # hmm
        var=np.mean((y-mu)**2); m2=np.mean(mu**2)
        r=max(m2/max(var-mu.mean(),1e-3),0.3)
        rmap[(mk,pos)]=min(r,100)
        cv2map[(mk,pos)]=max(np.mean(((y-mu)/np.maximum(mu,0.5))**2),0.05)
    # global fallback
    for mk,g in train_m.groupby('market_code'):
        y=g.actual.to_numpy(float); mu=g.mean_stat.fillna(y.mean()).to_numpy(float)
        rec=pd.DataFrame({'mu':mu,'y':y})
        # method of moments r: E[(y-mu)^2] = mu + mu^2/r -> 1/r = sum((y-mu)^2 - mu)/sum(mu^2)
        invr=np.sum((y-mu)**2 - mu)/np.sum(mu**2)
        rmap[(mk,'ALL')]=float(np.clip(1/max(invr,1e-3),0.3,100)); cv2map[(mk,'ALL')]=float(max(np.mean(((y-mu)/np.maximum(mu,0.5))**2),0.05))
        print(mk,'r_ALL',rmap[(mk,'ALL')],'cv2',cv2map[(mk,'ALL')])
    # evaluate F2 test 2025-26 pts alt
    te=hist[(~hist.is_main)&(hist.season=='2025-26')].copy()
    te=te[te.market_code.isin(['pts','reb','tpm','ast'])].copy()
    wshort=apply_minutes_w(te,mm)
    for mk in ['pts','reb','tpm','ast']:
        sub=te[te.market_code==mk].copy()
        if len(sub)==0: continue
        ww=wshort[te.market_code.to_numpy()==mk]
        mus=sub.mean_stat.to_numpy(float)*mm['r_short']
        mun=sub.mean_stat.to_numpy(float)*mm['r_norm']
        # fallback missing prior
        mfall=float(main[main.market_code==mk].actual.mean())
        mus=np.where(np.isfinite(mus),mus,mfall*mm['r_short']); mun=np.where(np.isfinite(mun),mun,mfall*mm['r_norm'])
        pos=sub.position.to_numpy(); r=np.array([rmap.get((mk,p),rmap[(mk,'ALL')]) for p in pos])
        # player dispersion shrink (cv2 from sd_stat/mean_stat)
        cv2p=(sub.sd_stat.to_numpy(float)/np.maximum(sub.mean_stat.to_numpy(float),0.5))**2
        cv2p=np.where(np.isfinite(cv2p),np.clip(cv2p,0.05,4.0),np.nan)
        cv2r=np.array([cv2map.get((mk,p),cv2map[(mk,'ALL')]) for p in pos])
        npr=np.nan_to_num(sub.n_prior.to_numpy(float),nan=0.0)
        k=10.0
        cv2_shr=np.where(np.isfinite(cv2p),(npr*cv2p+k*cv2r)/(npr+k),cv2r)
        r_use=np.clip(1.0/np.maximum(cv2_shr - 1.0/np.maximum(mun,0.5),0.01),0.3,100.0)
        x=sub.line.to_numpy(float); Lm=sub.main_line.to_numpy(float); pm=sub.p_main.to_numpy(float)
        y=sub.hit.to_numpy(float)
        p_mix=mix_anchor(x,Lm,pm,mus,mun,r_use,ww)
        p_gauss=gauss_anchor(x,Lm,pm,sub.sd_stat.fillna(sub.mean_stat).to_numpy(float))
        p_nb2=nb2_anchor(x,Lm,pm,r_use)
        p_nb2_role=nb2_anchor(x,Lm,pm,r)
        bdef=lambda p: np.mean((p-y)**2)
        lldef=lambda p: -np.mean(y*np.log(p)+(1-y)*np.log(1-p))
        print(f'{mk} n={len(sub)} brier mix={bdef(p_mix):.4f} gauss={bdef(p_gauss):.4f} nb2={bdef(p_nb2):.4f} nb2role={bdef(p_nb2_role):.4f} | ll mix={lldef(p_mix):.4f} g={lldef(p_gauss):.4f} n={lldef(p_nb2):.4f}')
