"""Fast Gaussian binary likelihood, game cluster profile bootstrap."""
import numpy as np
import pandas as pd
from scipy.special import ndtr,ndtri
from scipy.optimize import minimize_scalar
from .data import SEED,ROOT
from .calib import inference
# Gauss-Legendre integration of Plackett's derivative (20 nodes).
N,W=np.polynomial.legendre.leggauss(20)

def bvnorm(p,q,rho):
    a=ndtri(np.clip(p,1e-8,1-1e-8));b=ndtri(np.clip(q,1e-8,1-1e-8));ans=np.asarray(p)*np.asarray(q)
    for n,w in zip(N,W):
        r=rho*(n+1)/2;v=1-r*r
        ans=ans+w*rho/2*np.exp(-(a*a-2*r*a*b+b*b)/(2*v))/(2*np.pi*np.sqrt(v))
    return ans

def loglik(p,q,y,z,rho):
    both=bvnorm(p,q,rho)
    prob=np.where(y,np.where(z,both,p-both),np.where(z,q-both,1-p-q+both))
    return np.log(np.clip(prob,1e-12,1))

GRID=np.round(np.arange(-.5,.901,.01),2)

def likelihood_grid(p,q,y,z):
    """Integrate across adjacent .01 rho intervals, two Gauss nodes each.

    Unlike recomputing the integral from zero at every rho, this shares work.
    Four nodes on each interval give effectively machine precision here.
    """
    p,q,y,z=map(np.asarray,(p,q,y,z));a=ndtri(np.clip(p,1e-8,1-1e-8));b=ndtri(np.clip(q,1e-8,1-1e-8))
    aa=a*a+b*b;ab=2*a*b;nodes,weights=np.polynomial.legendre.leggauss(4)
    def ll(cdf):
        prob=np.where(y,np.where(z,cdf,p-cdf),np.where(z,q-cdf,1-p-q+cdf))
        return np.log(np.clip(prob,1e-12,1))
    yield 50,ll(p*q)
    for direction,indices in [(1,range(51,len(GRID))),(-1,range(49,-1,-1))]:
        cdf=p*q;last=0.
        for i in indices:
            rho=GRID[i];step=rho-last;delta=np.zeros_like(p,dtype=float)
            for node,weight in zip(nodes,weights):
                r=last+step*(node+1)/2;v=1-r*r
                delta+=weight*step/2*np.exp(-(aa-r*ab)/(2*v))/(2*np.pi*np.sqrt(v))
            cdf=cdf+delta;last=rho;yield i,ll(cdf)

def rho_mle(p,q,y,z):
    ll=np.empty(len(GRID))
    for i,values in likelihood_grid(p,q,y,z):ll[i]=values.sum()
    i=ll.argmax()
    opt=minimize_scalar(lambda r:-loglik(p,q,y,z,r).sum(),bounds=(GRID[max(0,i-1)],GRID[min(len(GRID)-1,i+1)]),method='bounded')
    return float(opt.x)

def pair_type(a,b):
    if a.game!=b.game:return 'XG'
    if a.pid==b.pid:return 'LAD' if a.market==b.market else 'SP'
    if a.team==b.team:return 'TM-S' if a.market==b.market else 'TM-D'
    if a.opponent==b.team:return 'OP-S' if a.market==b.market else 'OP-D'
    return None

def pairs(d,cap=200000):
    rng=np.random.default_rng(SEED);out=[]
    d=d[(d.kind=='MAIN')&(d.side=='over')&d.modal.astype(bool)&d.platt.notna()].drop_duplicates(['game','pid','market'])
    for sport,g in d.groupby('sport'):
        chunks=[]
        for game,x in g.groupby('game'):
            x=x.reset_index(drop=True);i,j=np.triu_indices(len(x),1)
            if not len(i):continue
            a=x.iloc[i].reset_index(drop=True);b=x.iloc[j].reset_index(drop=True)
            typ=np.where(a.pid==b.pid,'SP',np.where(a.team==b.team,np.where(a.market==b.market,'TM-S','TM-D'),np.where(a.opponent==b.team,np.where(a.market==b.market,'OP-S','OP-D'),'UNKNOWN')))
            chunks.append(pd.DataFrame(dict(sport=sport,type=typ,p=a.platt,q=b.platt,y=a.y,z=b.y,game=game,season=a.season)))
        # Sample uniformly from candidate cross-game row pairs within each slate.
        xg=[]
        for slate,x in g.groupby('slate'):
            n=min(2000,len(x)*(len(x)-1)//2);i=rng.integers(len(x),size=n);j=rng.integers(len(x),size=n);a=x.iloc[i].reset_index(drop=True);b=x.iloc[j].reset_index(drop=True);ok=a.game!=b.game
            xg.append(pd.DataFrame(dict(sport=sport,type='XG',p=a.platt[ok],q=b.platt[ok],y=a.y[ok],z=b.y[ok],game=a.game[ok]+'|'+b.game[ok],season=a.season[ok],game1=a.game[ok],game2=b.game[ok])))
        if xg:
            x=pd.concat(xg,ignore_index=True)
            if len(x)>cap:x=x.sample(cap,random_state=SEED)
            chunks.append(x)
        out.extend(chunks)
    gt=game_total_pairs(d)
    if len(gt):out.append(gt)
    return pd.concat(out,ignore_index=True)

def game_total_pairs(d):
    """Total marginals get Platt fits on strictly earlier cached NFL games."""
    from .calib import fit,predict
    d=d[(d.sport=='nfl')&(d.kind=='MAIN')&(d.side=='over')&d.modal.astype(bool)&d.platt.notna()].drop_duplicates(['game','pid','market'])
    games=pd.read_csv(ROOT/'data/raw/nfl_games.csv')
    games=games[games.season>=2020].dropna(subset=['home_score','away_score','total_line','over_odds','under_odds']).copy()
    games=games[(games.home_score+games.away_score)!=games.total_line].copy()
    def implied(a):
        a=np.asarray(a,float);out=np.empty_like(a);positive=a>0
        out[positive]=100/(100+a[positive]);out[~positive]=-a[~positive]/(100-a[~positive]);return out
    games['q']=implied(games.over_odds)/(implied(games.over_odds)+implied(games.under_odds))
    games['z']=((games.home_score+games.away_score)>games.total_line).astype(int)
    games['date']=pd.to_datetime(games.gameday)
    x=d.merge(games[['game_id','q','z']],left_on='gid',right_on='game_id')
    for block,indices in x.groupby('block_start').groups.items():
        train=games[games.date<block];model=fit(train.q,train.z)
        x.loc[indices,'q']=predict(model,x.loc[indices,'q'],'platt')
    x=x.dropna(subset=['q'])
    return pd.DataFrame(dict(sport='nfl',type='GT',p=x.platt,q=x.q,y=x.y,z=x.z,game=x.game,season=x.season))

def estimate(g,bootstrap=True):
    p,q,y,z=[g[c].to_numpy() for c in ['p','q','y','z']];rho=rho_mle(p,q,y,z)
    grid=GRID;games,ix=np.unique(g.game,return_inverse=True)
    ll=np.empty((len(grid),len(games)))
    for i,values in likelihood_grid(p,q,y,z):ll[i]=np.bincount(ix,weights=values,minlength=len(games))
    rng=np.random.default_rng(SEED);samples=[]
    cross='game1' in g and g.game1.notna().all()
    if cross:
        endpoints=[v.split('|') for v in games];nodes=np.unique(np.array(endpoints).ravel());lookup={v:i for i,v in enumerate(nodes)}
        left=np.array([lookup[v[0]] for v in endpoints]);right=np.array([lookup[v[1]] for v in endpoints])
    def weights_draw(n):
        count=len(nodes) if cross else len(games)
        draws=rng.integers(count,size=(n,count));weights=np.array([np.bincount(row,minlength=count) for row in draws])
        return weights[:,left]*weights[:,right] if cross else weights
    for start in range(0,999,32):
        weights=weights_draw(min(32,999-start));samples.extend(grid[(ll@weights.T).argmax(axis=0)])
    # Centered bootstrap null for two-sided rho test.
    samples=np.array(samples);pv=(1+np.sum(abs(samples-rho)>=abs(rho)))/1000
    lift=inference(y*z-p*q,g.game)
    # Ratio CI uses centered ratio influence with exact cluster ratio bootstrap.
    sums=np.bincount(ix,weights=y*z);den=np.bincount(ix,weights=p*q);rat=[]
    for start in range(0,9999,64):
        weights=weights_draw(min(64,9999-start));rat.extend((weights@sums)/np.maximum(weights@den,1e-12))
    return dict(rho=rho,ci=np.quantile(samples,[.025,.975]).tolist(),p=float(pv),n=len(g),games=len(nodes) if cross else len(games),underpowered=(len(nodes) if cross else len(games))<30,lift=float(sums.sum()/den.sum()),lift_ci=np.quantile(rat,[.025,.975]).tolist(),rho_reps=999,lift_reps=9999)
