"""MR-32 library: NFL dud-game NB mixture. Reuses MR-29 lib (bucket, OFFS, load_train) and MR-31 parametrisation."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/master-betting/research/model_continuous/nfl_alt_dispersion_2026-12-04')
from lib import OFFS, EDGES, bucket, load_train
from scipy.special import betainc
from scipy.stats import nbinom
from scipy.optimize import minimize
R='/workspace/master-betting'; D=R+'/research/model_continuous/nfl_dud_mixture_2026-12-04/'
MKS=['player_receptions','player_reception_yds','player_rush_yds']
FITS=json.load(open(R+'/research/model_continuous/nfl_alt_dispersion_2026-12-04/fits.json'))
def r_for(line,mk,regime):
    F=FITS['gate' if regime=='t2324' else 'final'][mk]; F=F['fit2324'] if regime=='t2324' else F
    line=np.asarray(line,float)
    if mk=='player_receptions': return np.full(len(line),float(F['nb_pool']))
    nb={int(k):v for k,v in F['nb_bucket'].items()}; b=bucket(line); return np.array([nb[k] for k in b])
def nsf(k,mu,r):
    """P(X>=k) for NB(mean mu, size r); k>=1 array"""
    k=np.asarray(k,float); mu=np.asarray(mu,float); r=np.asarray(r,float)
    q=mu/(r+mu)   # = 1-p_nb
    return betainc(k,r,q)     # = 1 - I_p(r,k) = P(X>=k)
def msf(k,mu,r,d,c): return (1-d)*nsf(k,mu,r)+d*nsf(k,c*mu,r)
def mpmf(x,mu,r,d,c): return (1-d)*nbinom.pmf(x,r,r/(r+mu))+d*nbinom.pmf(x,r,r/(r+c*mu))
def solve(line,p,r,d,c,lo0=0.01,hi0=600.0):
    k=np.floor(np.asarray(line,float))+1; n=len(k); lo=np.full(n,lo0); hi=np.full(n,hi0)
    d=np.broadcast_to(np.asarray(d,float),(n,)); c=np.broadcast_to(np.asarray(c,float),(n,))
    for _ in range(55):
        m=(lo+hi)/2; up=msf(k,m,r,d,c)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    m=(lo+hi)/2; ok=np.abs(msf(k,m,r,d,c)-p)<1e-3
    return np.where(ok,m,np.nan)
def nll(w,line,p,r,act,base_ok=None):
    """mean NLL over base_ok rows (rows where the PLAIN solve works). If the mixture cannot hit p on a base row
    (p > 1-d when c~0) the parameter point is infeasible and a large smooth penalty is returned (v2: v1 silently dropped those rows)."""
    d=1/(1+np.exp(-w[0])); c=1/(1+np.exp(-w[1])); mu=solve(line,p,r,d,c)
    if base_ok is None: base_ok=np.ones(len(line),bool)
    bad=np.isnan(mu)&base_ok
    if bad.any(): return 20.0+50.0*bad.mean()
    ok=base_ok
    return -np.log(np.maximum(mpmf(act[ok].astype(int),mu[ok],r[ok],d,c),1e-12)).mean()
def fit_dc(line,p,r,act,starts=([-2.5,-0.7],[-3.5,-2.0]),maxiter=300):
    base_ok=~np.isnan(solve(line,p,r,0.0,1.0)); best=None
    for s in starts:
        res=minimize(nll,s,args=(line,p,r,act,base_ok),method='Nelder-Mead',options=dict(maxiter=maxiter,xatol=1e-3,fatol=1e-7))
        if best is None or res.fun<best.fun: best=res
    return dict(d=float(1/(1+np.exp(-best.x[0]))),c=float(1/(1+np.exp(-best.x[1]))),nll=float(best.fun),nll_plain=float(nll([-30,0],line,p,r,act,base_ok)),n=int(base_ok.sum()))
POSMAP_REC={'WR':'WR','TE':'TE','RB':'RB','FB':'RB'}
POSMAP_RUSH={'QB':'QB','RB':'RB','FB':'RB'}
def pos_group(pos,mk):
    m=POSMAP_RUSH if mk=='player_rush_yds' else POSMAP_REC
    return pd.Series(pos).map(m).fillna('OTH').values
def weekly():
    W=pd.concat([pd.read_csv(R+f'/data/raw/nfl_week_{y}.csv',usecols=['player_id','player_display_name','position','season','week','game_id','team']) for y in (2023,2024,2025,2026)])
    return W
def games_fav():
    g=pd.read_csv(R+'/data/raw/nfl_games.csv'); g=g[g.season>=2023].copy()
    def dec(a): return np.where(a>0,1+a/100,1+100/-a)
    hd=dec(g.home_moneyline.values); ad=dec(g.away_moneyline.values)
    fav=np.where(np.isfinite(hd)&np.isfinite(ad)&(abs(hd-ad)>1e-9),np.where(hd<ad,'home','away'),None)
    sp=g.spread_line.values   # positive = home favored
    fav2=np.where(np.isfinite(sp)&(abs(sp)>=1),np.where(sp>0,'home','away'),None)
    g['fav_side']=np.where(pd.notna(fav),fav,fav2)
    g.loc[(g.fav_side.isna())&g.spread_line.notna()&(g.spread_line.abs()<1),'fav_side']='pickem'
    g.loc[(g.fav_side.isin(['home','away']))&g.spread_line.notna()&(g.spread_line.abs()<1),'fav_side']='pickem'
    return g[['game_id','season','home_team','away_team','fav_side','spread_line','home_moneyline','away_moneyline']]
ALIAS={'WSH':'WAS','LA':'LAR','JAC':'JAX','OAK':'LV','SD':'LAC','STL':'LAR'}
def al(t): return ALIAS.get(t,t)
def fav_flag(gid,team,G):
    """'fav' / 'dog' / 'pickem' / None for team in game gid"""
    r=G.get(gid)
    if r is None or r[2] is None: return None
    side=r[2]
    if side=='pickem': return 'pickem'
    t=al(team); h=al(r[0]); a=al(r[1])
    if t==h: return 'fav' if side=='home' else 'dog'
    if t==a: return 'fav' if side=='away' else 'dog'
    return None
def gmap():
    g=games_fav(); return {r.game_id:(r.home_team,r.away_team,r.fav_side if isinstance(r.fav_side,str) else None) for r in g.itertuples()}
def train_frames():
    T=load_train(); W=weekly(); w=W.drop_duplicates(['player_id','game_id'])[['player_id','game_id','position','team']]
    G=gmap(); out={}
    for mk,d in T.items():
        m=d.merge(w,left_on=['pid','gid'],right_on=['player_id','game_id'],how='left')
        m['grp']=pos_group(m.position,mk)
        m['fav']=[fav_flag(g,t,G) for g,t in zip(m.gid,m.team)]
        out[mk]=m.drop(columns=['player_id','game_id']).reset_index(drop=True)
    return out
def in_sample_delta(gaps): return max(0.0,-gaps)
def hitgap(p,y,thr=0.8):
    m=(p>=thr)&(p<0.999); return float((y[m]-p[m]).mean()) if m.any() else float('nan'),int(m.sum())

def params_for(df,mk,P):
    """P = fit params for market (groups/all). returns per-row d,c arrays"""
    d=np.zeros(len(df)); c=np.zeros(len(df))
    for i,g in enumerate(df.grp.values):
        q=P['groups'].get(g) or P['all']; d[i]=q['d']; c[i]=q['c']
    return d,c
def build_legs(df,mk,regime,P,keep=('gid','pid','grp','line','p','fav','season')):
    """one row per (anchor, offset): base probabilities of PLAIN and MIX for floor thr=floor(line)+1-off"""
    df=df.reset_index(drop=True); r=r_for(df.line.values,mk,regime)
    mu0=solve(df.line.values,df.p.values,r,0.0,1.0)
    dv,cv=params_for(df,mk,P); mu1=solve(df.line.values,df.p.values,r,dv,cv)
    ok=~np.isnan(mu0)&~np.isnan(mu1); out=[]
    for off in OFFS[mk]:
        thr=np.floor(df.line.values)+1-off; m=(thr>=1)&ok
        t=np.maximum(thr,1)
        b=pd.DataFrame({k:df[k].values for k in keep if k in df.columns})
        b['off']=off; b['thr']=thr; b['y']=(df.actual.values>=thr).astype(int)
        b['pP']=nsf(t,mu0,r); b['pM']=msf(t,mu1,r,dv,cv); b['lbk']=bucket(df.line.values) if mk!='player_receptions' else 0
        out.append(b[m])
    return pd.concat(out,ignore_index=True)
def add_arms(L,delta_mix,delta_plain):
    L=L.copy(); L['pF']=np.clip(L.pP-0.02,0,1); L['pD']=np.clip(L.pM-delta_mix,0,1); L['pPD']=np.clip(L.pP-delta_plain,0,1); return L
ARMS=[('PLAIN','pP'),('FLAT2','pF'),('MIX','pM'),('MIXD','pD'),('PLAIN_D','pPD')]
