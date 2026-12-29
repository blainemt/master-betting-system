"""NBA referee-crew tests. Date-based split: train = seasons 2023,2024 (2023-24, 2024-25); holdout = season 2025 (2025-26).
All crew indices are as-of (strictly earlier dates). Read-only on repo caches. Output: nba_ref_results.json, nba_games_refs_asof.csv, nba_official_index.csv"""
import pandas as pd, numpy as np, json
from collections import defaultdict
rng=np.random.default_rng(7)
K=30; BASE_N=300
g=pd.read_csv('nba_games_refs.csv',dtype={'gid':str}).sort_values(['date','gid']).reset_index(drop=True)
g['offs']=g.officials.str.split('|')
METRICS=['whistle','fta_rate','pace48','pts_tot']
S={m:defaultdict(float) for m in METRICS}; N=defaultdict(int)
idx={m:[] for m in METRICS}; ncrew=[]
hist={m:[] for m in METRICS}
dates=g.date.values
i=0
while i<len(g):
    j=i
    while j<len(g) and dates[j]==dates[i]: j+=1
    block=g.iloc[i:j]
    # compute features for this date's games using only prior state
    for _,r in block.iterrows():
        for m in METRICS:
            if len(hist[m])>=100:
                base=np.mean(hist[m][-BASE_N:])
                v=[S[m][o]/(N[o]+K) for o in r.offs]
                idx[m].append(np.mean(v))
            else: idx[m].append(np.nan)
        ncrew.append(np.mean([N[o] for o in r.offs]))
    # then update with this date's results
    for _,r in block.iterrows():
        for m in METRICS:
            if len(hist[m])>=100:
                base=np.mean(hist[m][-BASE_N:]); 
                for o in r.offs: S[m][o]+=r[m]-base
        for o in r.offs: N[o]+=1
    for _,r in block.iterrows():
        for m in METRICS: hist[m].append(r[m])
    i=j
for m in METRICS: g['crew_'+m]=idx[m]
g['crew_n_prior']=ncrew
g.drop(columns=['offs']).to_csv('nba_games_refs_asof.csv',index=False)
# per-official final table (through last game in data)
rows=[]
allm={m:np.mean(hist[m][-BASE_N:]) for m in METRICS}
for o in N:
    rows.append(dict(official=o,games=N[o],**{f'{m}_dev_shrunk':S[m][o]/(N[o]+K) for m in METRICS},**{f'{m}_dev_raw':(S[m][o]/N[o] if N[o] else np.nan) for m in METRICS}))
pd.DataFrame(rows).sort_values('games',ascending=False).to_csv('nba_official_index.csv',index=False)

R={'design':dict(K=K,baseline_games=BASE_N,train='season 2023,2024 (2023-24,2024-25)',holdout='season 2025 (2025-26)')}
tr=g[(g.season<=2024)&g.crew_whistle.notna()]; ho=g[(g.season==2025)]
# --- 1. validity: does as-of crew index predict game outcome deviation?
def slope(d,m):
    base=pd.Series(hist[m]).rolling(BASE_N,min_periods=100).mean().shift(1)  # approx baseline by game order
    base=base.reindex(range(len(g))).loc[d.index]
    y=(d[m]-base).values; x=d['crew_'+m].values; ok=~np.isnan(y)&~np.isnan(x)
    y,x=y[ok],x[ok]; b=np.cov(x,y)[0,1]/np.var(x,ddof=1)
    res=y-y.mean()-b*(x-x.mean()); se=np.sqrt(np.sum((x-x.mean())**2*res**2))/np.sum((x-x.mean())**2)
    return dict(n=int(ok.sum()),slope=float(b),se=float(se),sd_index=float(x.std()),corr=float(np.corrcoef(x,y)[0,1]),
                effect_per_1sd_idx=float(b*x.std()),game_sd=float(y.std()))
R['validity']={m:{'train':slope(tr,m),'holdout':slope(ho,m)} for m in METRICS}

# --- 2. player-level join
D='/workspace/master-betting/data/nba_factors/'
pf=pd.read_pickle(D+'player_features.pkl',)[['gid','pid','date','season','min','fta','fga','ftm','pts','pf','team','home']].copy()
pf['gid']=pf.gid.astype(str); pf['pid']=pf.pid.astype(str)
pf=pf.sort_values(['pid','date','gid'])
grp=pf.groupby('pid')
pf['cum_min']=grp['min'].cumsum()-pf['min']; pf['cum_fta']=grp['fta'].cumsum()-pf['fta']; pf['cum_fga']=grp['fga'].cumsum()-pf['fga']
pf['ft_per_fga']=np.where(pf.cum_fga>=150, pf.cum_fta/pf.cum_fga.replace(0,np.nan), np.nan)
pf['fta_per_min']=np.where(pf.cum_min>=200, pf.cum_fta/pf.cum_min, np.nan)
c=pd.read_pickle(D+'contracts.pkl'); c['gid']=c.gid.astype(str); c['pid']=c.pid.astype(str)
cols=['gid']+[x for x in g.columns if x.startswith('crew_')]
c=c.merge(g[cols],on='gid',how='left').merge(pf[['gid','pid','ft_per_fga','fta_per_min','min','fta','fga']],on=['gid','pid'],how='left')
pts=c[(c.market=='player_points')&c.crew_whistle.notna()].copy()
R['coverage']=dict(points_contracts_total=int((c.market=='player_points').sum()),with_crew_index=int(len(pts)),with_ft_rate=int(pts.ft_per_fga.notna().sum()),
                   by_season=pts.groupby('season').size().to_dict())

def logit(p): return np.log(p/(1-p))
def fit_offset(X,y,off,l2=1e-6):
    b=np.zeros(X.shape[1])
    for _ in range(50):
        z=off+X@b; p=1/(1+np.exp(-z)); W=p*(1-p)
        H=X.T@(X*W[:,None])+l2*np.eye(len(b)); gr=X.T@(y-p)-l2*b
        step=np.linalg.solve(H,gr); b+=step
        if np.abs(step).max()<1e-9: break
    return b
def ll(y,z): 
    p=np.clip(1/(1+np.exp(-z)),1e-9,1-1e-9); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot(vals,gids,n=2000):
    d=pd.DataFrame({'v':vals,'g':gids}).groupby('g').v.agg(['sum','count'])
    s=d['sum'].values; k=d['count'].values; out=[]
    for _ in range(n):
        ix=rng.integers(0,len(s),len(s)); out.append(s[ix].sum()/k[ix].sum())
    return [float(np.percentile(out,2.5)),float(np.percentile(out,97.5))]
trp=pts[pts.season<=2024]; hop=pts[pts.season==2025]
R['logit_tests']={}
for m in ['whistle','fta_rate','pace48','pts_tot']:
    sd=trp['crew_'+m].std()
    for name,use_ft in [('crew_only',False),('crew_x_ftrate',True)]:
        d_tr=trp.dropna(subset=['ft_per_fga']) if use_ft else trp; d_ho=hop.dropna(subset=['ft_per_fga']) if use_ft else hop
        def X(d):
            z=d['crew_'+m].values/sd
            cols=[np.ones(len(d)),z]
            if use_ft:
                f=(d.ft_per_fga.values-trp.ft_per_fga.mean())/trp.ft_per_fga.std(); cols+= [z*f]
            return np.column_stack(cols)
        b=fit_offset(X(d_tr),d_tr.y.values.astype(float),logit(d_tr.market_p.values))
        b0=fit_offset(np.ones((len(d_tr),1)),d_tr.y.values.astype(float),logit(d_tr.market_p.values))
        z_base=logit(d_ho.market_p.values)+b0[0]; z_mod=logit(d_ho.market_p.values)+X(d_ho)@b
        dl=ll(d_ho.y.values,z_base)-ll(d_ho.y.values,z_mod)  # positive = model better
        R['logit_tests'][f'{m}:{name}']=dict(n_train=len(d_tr),n_holdout=len(d_ho),coef_train=b.tolist(),
            holdout_logloss_base=float(ll(d_ho.y.values,z_base).mean()),holdout_logloss_model=float(ll(d_ho.y.values,z_mod).mean()),
            holdout_gain_per_row=float(dl.mean()),holdout_gain_ci95=boot(dl,d_ho.gid.values))
# --- 3. pre-specified bet rules (ROI at median decimal prices)
def roi(d,side):
    pay=np.where(side=='over',np.where(d.y==1,d.over_med-1,-1.0),np.where(d.y==0,d.under_med-1,-1.0)); return pay
rules={}
sdw=trp.crew_whistle.std(); sdf=trp.crew_fta_rate.std()
def rule(name,fn,side):
    out={}
    for lab,d in [('train',trp),('holdout',hop)]:
        s=d[fn(d)]
        if len(s)==0: out[lab]=dict(n=0); continue
        r=roi(s,side)
        out[lab]=dict(n=int(len(s)),games=int(s.gid.nunique()),hit=float((s.y==(1 if side=='over' else 0)).mean()),implied=float((s.market_p if side=='over' else 1-s.market_p).mean()),
                      roi=float(r.mean()),roi_ci95=boot(r,s.gid.values))
    rules[name]=out
rule('X1 over: ft_per_fga>=.35 & crew_fta_rate>=+1SD',lambda d:(d.ft_per_fga>=.35)&(d.crew_fta_rate>=sdf),'over')
rule('X2 under: ft_per_fga>=.35 & crew_fta_rate<=-1SD',lambda d:(d.ft_per_fga>=.35)&(d.crew_fta_rate<=-sdf),'under')
rule('W1 over: any player, crew_whistle>=+1SD',lambda d:d.crew_whistle>=sdw,'over')
rule('W2 under: any player, crew_whistle<=-1SD',lambda d:d.crew_whistle<=-sdw,'under')
rule('W3 over: high-FT player(>=.30) & crew_whistle>=+1SD',lambda d:(d.ft_per_fga>=.30)&(d.crew_whistle>=sdw),'over')
rule('W4 under: low-FT player(<.15) & crew_whistle<=-1SD',lambda d:(d.ft_per_fga<.15)&(d.crew_whistle<=-sdw),'under')
rule('P1 over: crew_pace>=+1SD',lambda d:d.crew_pace48>=trp.crew_pace48.std(),'over')
rule('P2 under: crew_pace<=-1SD',lambda d:d.crew_pace48<=-trp.crew_pace48.std(),'under')
R['rules']=rules
R['sd']=dict(whistle=float(sdw),fta_rate=float(sdf))
# --- 4. unpriced FT test: residual FTA vs player's as-of per-minute rate
ft=pf.merge(g[cols],on='gid',how='inner'); ft=ft[ft.fta_per_min.notna()&ft.crew_fta_rate.notna()&(ft['min']>=10)].copy()
ft['resid']=ft.fta-ft.fta_per_min*ft['min']
R['unpriced_fta']={}
for lab,d in [('train',ft[ft.season<=2024]),('holdout',ft[ft.season==2025])]:
    for m in ['fta_rate','whistle']:
        x=d['crew_'+m].values; y=d.resid.values; b=np.cov(x,y)[0,1]/np.var(x,ddof=1)
        res=y-y.mean()-b*(x-x.mean()); se=np.sqrt(np.sum((x-x.mean())**2*res**2))/np.sum((x-x.mean())**2)
        # cluster by game for se
        dd=pd.DataFrame({'x':x-x.mean(),'r':res,'g':d.gid.values}); cl=dd.assign(s=dd.x*dd.r).groupby('g').s.sum(); se_cl=np.sqrt((cl**2).sum())/np.sum(dd.x**2)
        # high-FT players only
        hi=d.ft_per_fga.values>=.30
        x2,y2=x[hi],y[hi]; b2=np.cov(x2,y2)[0,1]/np.var(x2,ddof=1)
        R['unpriced_fta'][f'{lab}:{m}']=dict(n_player_games=len(d),slope_fta_per_1unit_index=float(b),se_cluster=float(se_cl),
             fta_per_player_game_per_1sd=float(b*x.std()),mean_resid=float(y.mean()),n_hiFT=int(hi.sum()),slope_hiFT=float(b2),per_1sd_hiFT=float(b2*x2.std()))
json.dump(R,open('nba_ref_results.json','w'),indent=1,default=float)
print(json.dumps(R,indent=1,default=float)[:9000])
