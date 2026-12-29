"""Frozen monotone probability repair; fitting is explicit and never runs on serve.

Selected-leg maps are venue/side specific. They are not a complementary CDF or
an unconditional participation model. They must not be used for both sides of a
contract to construct an arbitrage or price integer pushes.
"""
import math


def fit(rows, *, clip=.01, prior_strength=20.):
    import numpy as np
    from scipy.optimize import minimize
    from scipy.special import logit, expit
    if not rows or len({r['y'] for r in rows}) < 2:
        return None
    p=np.array([r['p'] for r in rows]);y=np.array([r['y'] for r in rows])
    z=logit(np.clip(p,clip,1-clip))
    def obj(v):
        a=v[0]*z+v[1]
        return float(np.sum(np.logaddexp(0,a)-y*a)+prior_strength*((v[0]-1)**2+v[1]**2)/2)
    opt=minimize(obj,[1.,0.],method='L-BFGS-B',bounds=[(.05,3.),(-4.,4.)])
    if not opt.success:
        raise RuntimeError(opt.message)
    return dict(slope=float(opt.x[0]),intercept=float(opt.x[1]),clip=clip,n=len(rows),prior_strength=prior_strength)


def predict(p, artifact):
    if isinstance(p,bool) or not isinstance(p,(float,int)) or not math.isfinite(p) or not 0<=p<=1:
        raise ValueError('Finite probability between zero and one required')
    clip=artifact['clip'];p=min(1-clip,max(clip,p))
    z=artifact['slope']*math.log(p/(1-p))+artifact['intercept']
    return 1/(1+math.exp(-z))


def apply(p, artifact, *, asof, sport, market, side, venue, model_version=None):
    """Return None when evidence scope, version or time does not match.

    This is an optional offline adapter. Shared serving artifacts are untouched.
    The evaluation cutoff includes all holdout results consulted for promotion.
    """
    if artifact.get('status')!='validated_oos':
        return None
    if (sport,market,side,venue)!=tuple(artifact.get(k) for k in ('sport','market','side','venue')):
        return None
    if not artifact.get('evaluation_through') or asof[:10]<=artifact['evaluation_through']:
        return None
    if model_version not in artifact.get('supported_model_versions',[]):
        return None
    return predict(p,artifact)
