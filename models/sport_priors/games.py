"""Independent team-score research models using official cached score histories.
No SBR-trained NHL artifacts are loaded. Historical archive lines are descriptive
benchmarks only: their original pregame capture times are not certified.
"""
from collections import defaultdict
from itertools import groupby
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.special import expit, logit
from .core import fit_cdf, transform
from .validation import metrics, paired_loss


def panel(games, sport):
    default = 3. if sport == 'nhl' else 23. if sport == 'nfl' else 28.
    histories, out = defaultdict(list), []
    for day, batch in groupby(games, key=lambda g: g['date']):
        batch = list(batch)
        for g in batch:
            features = []
            for side in ('home','away'):
                h = histories[g[side]]
                current = [r for r in h if r['season']==g['season']][-10:]
                last = [r for r in h if r['season']==g['season']-1][-20:]
                older = [r for r in h if r['season']<g['season']-1][-40:]
                for field in ('scored','allowed'):
                    career = (sum(r[field] for r in older)+6*default)/(len(older)+6)
                    prior = (sum(r[field] for r in last)+6*career)/(len(last)+6)
                    mu = (sum(r[field] for r in current)+5*prior)/(len(current)+5)
                    features.append(mu)
                features.append(min(len(current),10))
            completed = g.get('home_score') is not None and g.get('away_score') is not None
            out.append(dict(g, x=features, margin=g['home_score']-g['away_score'] if completed else None,
                            total=g['home_score']+g['away_score'] if completed else None))
        for g in batch:
            if g.get('home_score') is None or g.get('away_score') is None:
                continue
            for side, other in [('home','away'),('away','home')]:
                histories[g[side]].append(dict(date=day,season=g['season'],scored=g[side+'_score'],allowed=g[other+'_score']))
    return out


def fit_games(games, sport):
    rows = panel(games, sport)
    out, artifacts = {}, {}
    for target in ('margin','total'):
        train = [r for r in rows if r['season']<=2023 and r[target] is not None]
        cal = [r for r in rows if r['season']==2024 and r[target] is not None]
        if len(train)<100 or len(cal)<100:
            out[target] = dict(status='insufficient data')
            continue
        model = make_pipeline(StandardScaler(),Ridge(alpha=100.))
        model.fit([r['x'] for r in train],[r[target] for r in train])
        residuals = np.quantile(np.array([r[target] for r in train])-model.predict([r['x'] for r in train]),np.linspace(0,1,501))
        def probability(rs, means):
            lines = np.array([-r.get('home_spread',0.) if target=='margin' and r.get('home_spread') is not None else
                              r.get('total_line') if target=='total' and r.get('total_line') is not None else
                              0. if target=='margin' else 6. if sport=='nhl' else 46. if sport=='nfl' else 56. for r in rs])
            p = 1-np.interp(lines-means,residuals,(np.arange(501)+.5)/501,left=0.,right=1.)
            y = np.array([r[target]>line for r,line in zip(rs,lines)],int)
            return p,y,lines
        pc,yc,_ = probability(cal,model.predict([r['x'] for r in cal]))
        coef = fit_cdf(pc,yc)
        tests={}
        for season in (2025,2026):
            test = [r for r in rows if r['season']==season and r[target] is not None]
            if not test:
                continue
            p,y,lines = probability(test,model.predict([r['x'] for r in test]))
            # Exact pushes are excluded; after calibration remains conditional on
            # this evaluation population. Candidate tool never flags these games.
            keep = np.array([r[target]!=line for r,line in zip(test,lines)])
            p,y=p[keep],y[keep];a=transform(p,coef);ids=[r['gid'] for r,k in zip(test,keep) if k]
            tests[str(season)] = dict(before=metrics(p,y,ids),after=metrics(a,y,ids),paired=paired_loss(p,a,y,ids),
                                      pushes_excluded=int((~keep).sum()),timing_certified=False)
        # Export pure JSON ridge weights, avoiding pickle import side effects.
        scaler, ridge = model.steps[0][1], model.steps[1][1]
        artifacts[target]=dict(mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist(),coef=ridge.coef_.tolist(),intercept=float(ridge.intercept_),
                               residuals=residuals.tolist(),calibration=coef,training_cutoff=max(r['date'] for r in train),
                               calibration_cutoff=max(r['date'] for r in cal))
        out[target] = dict(status='paper; historical line timing uncertified',tests=tests)
    return out,artifacts
