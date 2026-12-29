"""Offline two-leg Gaussian copula validation; no serving hook or orders."""
import numpy as np
from scipy.optimize import minimize_scalar
from .dependence import bvnorm,loglik
from models.v2.nfl.v4_metrics import evaluate,cluster_ci


def fit_rho(earlier):
    p,q,y,z=[earlier[k].to_numpy() for k in ['p1','p2','y1','y2']]
    result=minimize_scalar(lambda r:-loglik(p,q,y,z,r).sum(),bounds=(-.5,.9),method='bounded')
    return float(result.x)


def walkforward_pairs(frame,min_games=20):
    """Fit each family on strictly prior PT dates; unfit rows abstain."""
    d=frame.copy();d['candidate']=np.nan;d['rho']=np.nan;d['train_max_date']=None;fits=[]
    for family,x in d.groupby('family',sort=True):
        for date,v in x.groupby('date',sort=True):
            train=x[x.date<date]
            if train.game_id.nunique()<min_games:continue
            assert train.date.max()<date
            rho=fit_rho(train)
            d.loc[v.index,'candidate']=np.clip(bvnorm(v.p1.to_numpy(),v.p2.to_numpy(),rho),1e-9,1-1e-9)
            d.loc[v.index,'rho']=rho;d.loc[v.index,'train_max_date']=train.date.max()
            fits.append(dict(family=family,test_date=date,train_max_date=train.date.max(),train_games=int(train.game_id.nunique()),train_pairs=len(train),rho=rho))
    return d,fits


def descriptive(frame):
    if not len(frame):return {'n':0,'games':0}
    # Residual Pearson measures standardized forecast errors, not latent rho.
    e=frame.y1.to_numpy()-frame.p1.to_numpy();f=frame.y2.to_numpy()-frame.p2.to_numpy()
    cov=e*f
    return dict(n=len(frame),games=int(frame.game_id.nunique()),dates=int(frame.date.nunique()),joint_hit=float((frame.y1*frame.y2).mean()),independent_joint=float((frame.p1*frame.p2).mean()),residual_cross=float(cov.mean()),residual_cross_ci=cluster_ci(cov,frame.game_id,seed=10302026)[0],residual_pearson=float(np.corrcoef(e,f)[0,1]) if np.std(e)>0 and np.std(f)>0 else None,pooled_latent_rho_descriptive=fit_rho(frame))


def score(frame):
    d=frame.copy();d['truth']=(d.y1*d.y2).astype(int);d['incumbent']=d.p1*d.p2
    return evaluate(d,after='candidate',seed=10302026)
