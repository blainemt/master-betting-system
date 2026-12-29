"""Score frozen goalie shift (frozen_goalie.json, commit 61c414741): H3 2026-27 box scores; K1/K2 Kalshi tracker NHL player_points last pre-tip rows."""
import json,numpy as np,pandas as pd
from scipy.stats import poisson
from scipy.optimize import brentq
F=json.load(open('frozen_goalie.json'));b=F['coef'];bk=F['BK_mean_fit']
D=pd.read_csv('nhl/skater_rows.csv.gz');D['GQ']=D.GQ.fillna(0.)
def boot(d,col,seed=20261217):
    t=d.groupby('game')[col].agg(['sum','count']);s,n=t['sum'].to_numpy(),t['count'].to_numpy()
    i=np.random.default_rng(seed).integers(0,len(n),(10000,len(n)));bb=s[i].sum(1)/n[i].sum(1)
    p=min(1.,float((2*min((bb<=0).sum(),(bb>=0).sum())+1)/10001));return [round(float(s.sum()/n.sum()),6),np.quantile(bb,[.025,.975]).round(6).tolist(),round(p,4)]
def bll(y,p):p=np.clip(p,1e-6,1-1e-6);return y*np.log(p)+(1-y)*np.log1p(-p)
out={}
# H3: frozen full model (a,GQ,BK) vs baseline with frozen-era intercept fit on 2023-25 (refit baseline a on same data for fairness)
H=D[D.season<=2025];T=D[(D.season==2026)&(D.lam0>0)].copy()
a0=np.log(H.y.sum()/H.lam0.sum())
l0=T.lam0*np.exp(a0);l1=T.lam0*np.exp(b['a']+b['GQ']*T.GQ+b['BK']*T.BK);y=T.y.to_numpy()
T['g_pois']=poisson.logpmf(y,l1)-poisson.logpmf(y,l0)
for k in (1,2):T[f'g_{k}']=bll((y>=k)*1.,1-poisson.cdf(k-1,l1))-bll((y>=k)*1.,1-poisson.cdf(k-1,l0))
out['H3_2026_27_box']=dict(n=len(T),games=int(T.game.nunique()),dates=f"{T.date.min()}..{T.date.max()}",pois_ll_gain=boot(T,'g_pois'),bin1_ll_gain=boot(T,'g_1'),bin2_ll_gain=boot(T,'g_2'))
# Kalshi
team=D[D.season==2026].groupby(['date','team']).agg(GQ=('GQ','first'),BK=('BK','first'),opp=('opp','first')).reset_index()
key={(r.date,r.team):(r.GQ,r.BK,r.opp) for r in team.itertuples()}
meta={}
for l in open('/workspace/master-betting/research/forward_tracker/log.jsonl'):
    if '"nhl"' not in l:continue
    r=json.loads(l);meta[r['ticker']]=(r.get('team'),r.get('threshold'),r.get('player'))
K=pd.read_csv('health_rows_last.csv.gz');K=K[(K.sport=='nhl')&(K.market=='player_points')].copy()
K['team']=[meta.get(t,(None,None,None))[0] for t in K.ticker];K['k']=[meta.get(t,(None,None,None))[1] for t in K.ticker]
f=[];miss=0
for r in K.itertuples():
    v=key.get((r.date,r.team))
    if v is None:f.append(np.nan);miss+=1;continue
    f.append(np.exp(b['GQ']*v[0]+b['BK']*(v[1]-bk)))
K['f']=f;n_all=len(K);K=K[K.f.notna()&K.k.notna()].copy();K['k']=K.k.astype(int)
def lam_of(pyes,k):
    pyes=min(max(pyes,1e-4),1-1e-4);return brentq(lambda L:1-poisson.cdf(k-1,L)-pyes,1e-6,50)
def shift(p,side,k,f):
    py=p if side=='yes' else 1-p;L=lam_of(py,k);py2=1-poisson.cdf(k-1,L*f);return float(np.clip(py2 if side=='yes' else 1-py2,.001,.999))
K['ask2']=[shift(a,s,k,ff) for a,s,k,ff in zip(K.ask,K.side,K.k,K.f)];K['p2']=[shift(a,s,k,ff) for a,s,k,ff in zip(K.p,K.side,K.k,K.f)]
def ll(y,p):p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
K['K1']=(K.ask2-K.y)**2-(K.ask-K.y)**2;K['K2']=(K.p2-K.y)**2-(K.p-K.y)**2;K['K1L']=ll(K.y,K.ask2)-ll(K.y,K.ask);K['K2L']=ll(K.y,K.p2)-ll(K.y,K.p)
K['lf']=np.log(K.f);K['sgn']=np.where(K.side=='yes',1,-1);K['z']=K.sgn*K.lf;K['res']=K.y-K.ask
# slope of residual on z, game-cluster bootstrap
g=K.game.unique();rng=np.random.default_rng(20261217);sl=[]
idx={x:np.where(K.game.to_numpy()==x)[0] for x in g}
def slope(ix):z=K.z.to_numpy()[ix];r=K.res.to_numpy()[ix];z=z-z.mean();return float((z*(r-r.mean())).sum()/(z*z).sum())
full=slope(np.arange(len(K)))
for _ in range(5000):sel=rng.choice(g,len(g));sl.append(slope(np.concatenate([idx[x] for x in sel])))
out['kalshi']=dict(rows_all=n_all,unmatched=miss,n=len(K),games=int(K.game.nunique()),dates=sorted(K.date.unique()),mean_abs_logf=round(float(K.lf.abs().mean()),5),max_abs_logf=round(float(K.lf.abs().max()),5),mean_abs_ask_move=round(float((K.ask2-K.ask).abs().mean()),5),
  K1_brier_ask2_minus_ask=boot(K,'K1'),K2_brier_p2_minus_p=boot(K,'K2'),K1_ll=boot(K,'K1L'),K2_ll=boot(K,'K2L'),slope_resid_on_z=[round(full,4),np.quantile(sl,[.025,.975]).round(4).tolist()])
B=K[K.f>1.0]  # shift up = weak/backup goalie
out['kalshi_weak_goalie_subset']=dict(n=len(B),games=int(B.game.nunique()),K1=boot(B,'K1'),K2=boot(B,'K2'))
# Holm over H1,H2 (from goalie_wf.json), K1,K2 (Brier); improving = positive LL gain / negative Brier delta
W=json.load(open('goalie_wf.json'))['folds'];P={'H1':W['H1']['pois_ll_gain'][2],'H2':W['H2']['pois_ll_gain'][2],'K1':out['kalshi']['K1_brier_ask2_minus_ask'][2],'K2':out['kalshi']['K2_brier_p2_minus_p'][2]}
o=sorted(P,key=P.get);run=0;adj={}
for i,kk in enumerate(o):run=max(run,(len(o)-i)*P[kk]);adj[kk]=min(1,run)
out['holm']=adj
json.dump(out,open('goalie_score.json','w'),indent=1);print(json.dumps(out,indent=1))
