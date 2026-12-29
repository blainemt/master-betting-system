import json,numpy as np,pandas as pd
from scipy.stats import norm
SEED=20261210;B=2000;MINH=30
d=pd.read_parquet('data/cbb/oos_predictions.parquet')
d['night']=d.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
d['a']=d.home_score+d.away_score
d['e']=d.a-d.mean_total
d['wt']=1/d.sd_total**2
d['close']=d.total
d=d.sort_values(['season','night','game_id']).reset_index(drop=True)
WS={'3':3,'7':7,'14':14,'ALL':None}

def roll_feature(df,col,w,minh=MINH):
    """df has season, night, col; returns array (aligned to df.index) of trailing game-weighted mean over prior w game-nights (strictly earlier) and hist flag"""
    x=np.zeros(len(df));h=np.zeros(len(df),bool)
    for s,g in df.groupby('season'):
        n=g.groupby('night')[col].agg(['sum','count']).sort_index()
        ns=n['sum'].values;nc=n['count'].values
        cs=np.concatenate([[0],np.cumsum(ns)]);cc=np.concatenate([[0],np.cumsum(nc)])
        val={};hist={}
        for i,nt in enumerate(n.index):
            lo=0 if w is None else max(0,i-w)
            S=cs[i]-cs[lo];C=cc[i]-cc[lo]
            if C>=minh: val[nt]=S/C;hist[nt]=True
            else: val[nt]=0.0;hist[nt]=False
        x[g.index]=g.night.map(val).values;h[g.index]=g.night.map(hist).values
    return x,h
for k,w in WS.items():
    d['x_'+k],d['h_'+k]=roll_feature(d,'e',w)
cl=d[d.close.notna()].copy()
cl['r']=cl.a-cl.close
cl=cl.reset_index(drop=True)
for k,w in WS.items():
    cl['xr_'+k],cl['hr_'+k]=roll_feature(cl,'r',w)

def nll(a,mu,sd): return 0.5*np.log(2*np.pi*sd**2)+(a-mu)**2/(2*sd**2)
def crps(a,mu,sd):
    z=(a-mu)/sd;return sd*(z*(2*norm.cdf(z)-1)+2*norm.pdf(z)-1/np.sqrt(np.pi))
def wm(v,w): return float((v*w).sum()/w.sum())

def fit_arms(tr):
    s=wm(tr.e.values,tr.wt.values);P={'s':s}
    for k in WS:
        x=np.where(tr['h_'+k],tr['x_'+k],0.0);e=tr.e.values;w=tr.wt.values
        P['k2_'+k]=float((w*x*e).sum()/(w*x*x).sum())
        xs=np.where(tr['h_'+k],tr['x_'+k]-s,0.0)
        P['k3_'+k]=float((w*xs*(e-s)).sum()/(w*xs*xs).sum())
    return P
def means(te,P,own_s):
    M={'M0':te.mean_total.values,'M1':te.mean_total.values+P['s'],'M1o':te.mean_total.values+own_s}
    for k in WS:
        x=np.where(te['h_'+k],te['x_'+k],0.0)
        M['M2_'+k]=te.mean_total.values+P['k2_'+k]*x
        xs=np.where(te['h_'+k],te['x_'+k]-P['s'],0.0)
        M['M3_'+k]=te.mean_total.values+P['s']+P['k3_'+k]*xs
    return M
rows=[];fits={}
for s in [2025,2026]:
    tr=d[d.season!=s];te=d[d.season==s].copy()
    P=fit_arms(tr);fits[s]=P
    own=wm(te.e.values,te.wt.values)
    M=means(te,P,own)
    a=te.a.values;sd=te.sd_total.values
    for nm,mu in M.items():
        te['n_'+nm]=nll(a,mu,sd);te['c_'+nm]=crps(a,mu,sd)
        # fitted-sd sensitivity: scalar c from TRAINING residuals of the same arm
        Mtr=means(tr,P,wm(tr.e.values,tr.wt.values))[nm]
        c=np.sqrt(np.mean(((tr.a.values-Mtr)/tr.sd_total.values)**2))
        te['nf_'+nm]=nll(a,mu,sd*c);P['c_'+nm]=float(c)
    # close arms on subset
    hasc=te.close.notna()
    te['n_C0']=np.where(hasc,nll(a,te.close.fillna(0).values,sd),np.nan)
    te['c_C0']=np.where(hasc,crps(a,te.close.fillna(0).values,sd),np.nan)
    trc=tr[tr.close.notna()];rms=np.sqrt(np.mean(((trc.a-trc.close)/trc.sd_total)**2))
    te['n_C1']=np.where(hasc,nll(a,te.close.fillna(0).values,sd*rms),np.nan);P['c_close_rms']=float(rms)
    rows.append(te)
R=pd.concat(rows).reset_index(drop=True)
ARMS=['M1','M1o']+[f'M{j}_{k}' for j in (2,3) for k in WS]
rng=np.random.default_rng(SEED)
def boot(df,col,sub=None):
    """night-clustered bootstrap CI of mean of col (NaN rows dropped); returns mean,lo,hi"""
    x=df[['season','night',col]].dropna()
    g=x.groupby(['season','night'])[col].agg(['sum','count']).values
    r=np.random.default_rng(SEED);idx=r.integers(0,len(g),(B,len(g)))
    v=g[idx,0].sum(1)/g[idx,1].sum(1)
    return [float(x[col].mean())]+np.percentile(v,[2.5,97.5]).tolist()
def deltas(df,metric='n'):
    out={}
    for X in ARMS:
        df['d0_'+X]=df[f'{metric}_M0']-df[f'{metric}_{X}']
        df['d1_'+X]=df[f'{metric}_M1']-df[f'{metric}_{X}']
        out[X]={'vs_M0':boot(df,'d0_'+X),'vs_M1':boot(df,'d1_'+X)}
    return out
res={'fits':{int(k):v for k,v in fits.items()}}
res['n']={int(s):int((R.season==s).sum()) for s in [2025,2026]};res['nights']={int(s):int(R[R.season==s].night.nunique()) for s in [2025,2026]}
res['n_hist']={k:{int(s):int(R[R.season==s]['h_'+k].sum()) for s in [2025,2026]} for k in WS}
res['mean_e']={int(s):[float(R[R.season==s].e.mean()),float(R[R.season==s].e.std())] for s in [2025,2026]}
res['mean_r_close']={int(s):float((R[(R.season==s)&R.close.notna()].a-R[(R.season==s)&R.close.notna()].close).mean()) for s in [2025,2026]}
res['nll_abs']={int(s):{m:float(R[R.season==s]['n_'+m].mean()) for m in ['M0','M1','M1o','M2_7','M3_7']} for s in [2025,2026]}
for lab,sub in [('2025',R[R.season==2025].copy()),('2026',R[R.season==2026].copy()),('pooled',R.copy())]:
    res.setdefault('nll',{})[lab]=deltas(sub,'n')
    res.setdefault('crps',{})[lab]={X:{'vs_M0':boot(sub.assign(z=sub['c_M0']-sub['c_'+X]),'z'),'vs_M1':boot(sub.assign(z=sub['c_M1']-sub['c_'+X]),'z')} for X in ARMS}
    res.setdefault('nll_fittedsd',{})[lab]={X:{'vs_M0':boot(sub.assign(z=sub['nf_M0']-sub['nf_'+X]),'z'),'vs_M1':boot(sub.assign(z=sub['nf_M1']-sub['nf_'+X]),'z')} for X in ARMS}
# close comparison on close subset
Rc=R[R.close.notna()].copy()
cc={}
for lab,sub in [('2025',Rc[Rc.season==2025]),('2026',Rc[Rc.season==2026]),('pooled',Rc)]:
    sub=sub.copy();o={'n':len(sub),'nll':{m:float(sub['n_'+m].mean()) for m in ['M0','M1','M1o','C0','C1']+[f'M{j}_{k}' for j in (2,3) for k in WS]}}
    sub['g']=sub.n_M0-sub.n_C0;o['M0_minus_C0']=boot(sub,'g')
    sub['g1']=sub.n_M0-sub.n_C1;o['M0_minus_C1']=boot(sub,'g1')
    gap=float(sub.g.mean())
    o['share_gap_closed']={X:(float((sub.n_M0-sub['n_'+X]).mean()/gap) if gap>0 else None) for X in ARMS}
    o['X_minus_C0']={X:boot(sub.assign(z=sub['n_C0']-sub['n_'+X]),'z') for X in ['M0','M1','M2_7','M3_7','M1o']}
    cc[lab]=o
res['vs_close']=cc
# keep rule
def passes(X):
    ok=True
    for s in ['2025','2026']:
        ok&=res['nll'][s][X]['vs_M0'][0]>=0.001 and res['nll'][s][X]['vs_M1'][0]>=0.001
    return bool(ok)
res['spec_pass']={X:passes(X) for X in ARMS if X[:2] in('M2','M3') and X.split('_')[1]!='ALL'}
res['strict_pass']={X:bool(res['spec_pass'][X] and res['nll']['pooled'][X]['vs_M1'][1]>0) for X in res['spec_pass']}
res['M1_beats_M0_both_seasons_0.001']=bool(all(res['nll'][s]['M1']['vs_M0'][0]>=0.001 for s in ['2025','2026']))
res['KEEP']=bool(any(res['strict_pass'].values()))
# persistence
def ols_cluster(df,y,x,cl_col='night'):
    # season intercepts, cluster-robust CR1 by (season,night)
    df=df.copy();g=df.season.astype(str)+df.night
    X=np.column_stack([df[x].values]+[(df.season==s).astype(float).values for s in sorted(df.season.unique())])
    Y=df[y].values
    XtXi=np.linalg.inv(X.T@X);b=XtXi@X.T@Y;u=Y-X@b
    codes=pd.factorize(g)[0];G=codes.max()+1
    S=np.zeros((G,X.shape[1]));np.add.at(S,codes,X*u[:,None])
    V=XtXi@(S.T@S)@XtXi;n,p=X.shape;V*=G/(G-1)*(n-1)/(n-p)
    return float(b[0]),float(np.sqrt(V[0,0])),int(n),int(G)
def hac_night(df,ycol,xcol,lag):
    # night-level WLS with season intercepts, NW(Bartlett) SE; nights ordered within season
    rows=[]
    for s,g in df.groupby('season'):
        n=g.groupby('night').agg(y=(ycol,'mean'),x=(xcol,'first'),h=('hflag','first'),c=(ycol,'count'));rows.append(n.assign(season=s))
    n=pd.concat(rows);n=n[n.h];
    X=np.column_stack([n.x.values]+[(n.season==s).astype(float).values for s in sorted(n.season.unique())]);Y=n.y.values;w=n.c.values.astype(float)
    W=np.diag(w);b=np.linalg.solve(X.T@W@X,X.T@W@Y);u=Y-X@b
    sc=X*(w*u)[:,None]
    # NW per season block concatenated (no cross-season links)
    Smat=sc.T@sc
    for l in range(1,lag+1):
        for s in n.season.unique():
            idx=np.where(n.season.values==s)[0];z=sc[idx]
            if len(z)>l: Gm=z[l:].T@z[:-l];Smat+=(1-l/(lag+1))*(Gm+Gm.T)
    A=np.linalg.inv(X.T@W@X);V=A@Smat@A
    return float(b[0]),float(np.sqrt(V[0,0])),int(len(n))
pers={}
for k in ['3','7','14']:
    o={}
    for lab,seasons in [('2025',[2025]),('2026',[2026]),('pooled',[2025,2026])]:
        a_=R[R.season.isin(seasons)&R['h_'+k]];b_=cl[cl.season.isin(seasons)&cl['hr_'+k]]
        o[lab]={'model_e':dict(zip(['slope','se','n','nights'],ols_cluster(a_,'e','x_'+k))),'close_r':dict(zip(['slope','se','n','nights'],ols_cluster(b_,'r','xr_'+k)))}
        a2=R[R.season.isin(seasons)].assign(hflag=lambda z:z['h_'+k]);b2=cl[cl.season.isin(seasons)].assign(hflag=lambda z:z['hr_'+k])
        o[lab]['model_e_night_hac']=dict(zip(['slope','se','nights'],hac_night(a2,'e','x_'+k,int(k))))
        o[lab]['close_r_night_hac']=dict(zip(['slope','se','nights'],hac_night(b2,'r','xr_'+k,int(k))))
    pers[k]=o
res['persistence']=pers
json.dump(res,open('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/results.json','w'),indent=1)
R[['game_id','season','night','a','mean_total','sd_total','close','e','x_3','x_7','x_14','x_ALL']+[c for c in R.columns if c.startswith('n_')]].to_csv('research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/game_level_scores.csv',index=False)
print(json.dumps({k:res[k] for k in ['fits','n','nights','n_hist','mean_e','mean_r_close','nll_abs','spec_pass','strict_pass','M1_beats_M0_both_seasons_0.001','KEEP']},indent=1))
