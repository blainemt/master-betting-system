"""Single evaluation entry point for study workers.

Input: one row per unit-stake bet; event_id identifies bootstrap clusters,
season is an integer, win is boolean and price is executed decimal odds.
Optional p_model/p_market are probabilities of the selected side. No selection
or price substitution occurs here. Empty populations retain p=1 in the family.
"""
import numpy as np
import pandas as pd
from models.methods_m1.core import bootstrap as _m1_bootstrap

MIN_GAMES = 10   # below this, no p-value or CI is reported (M1 lesson: tiny identical-outcome cells gave p=0)
REPS = 5000


def bootstrap(games, values, reps=REPS):
    """Game-clustered bootstrap with guards: p=(1+#draws<=0)/(reps+1); None CI/p=1 when < MIN_GAMES clusters
    or when every value is identical (a degenerate cell cannot be significant)."""
    games = np.asarray(games); values = np.asarray(values, float)
    if len(values) == 0 or len(set(games.tolist())) < MIN_GAMES or np.ptp(values) == 0:
        return {'ci': [None, None], 'p': 1.0, 'guard': 'underpowered_or_degenerate'}
    b = _m1_bootstrap(games, values, reps)
    b['p'] = (1 + b['p'] * reps) / (reps + 1)
    return b


def training_guard(train, opportunity_col='opportunity'):
    """M1 lesson (B2 defect): DNP / zero-opportunity rows must not enter count-model training.
    Returns the filtered frame and the number of rows dropped; raises if the column is missing."""
    if opportunity_col not in train:
        raise KeyError(f'training frame lacks {opportunity_col!r}; cannot verify DNP exclusion')
    keep = train[opportunity_col].fillna(0) > 0
    return train.loc[keep], int((~keep).sum())


def tail_coverage(actual, lo, hi, nominal=.90, tolerance=.05):
    """M1 lesson (B2 tails too tight): central-interval coverage on held-out rows. Flags 'too_tight' when coverage is
    more than `tolerance` below nominal; callers must not promote a distribution that is flagged."""
    a = np.asarray(actual, float); cov = float(np.mean((a >= np.asarray(lo)) & (a <= np.asarray(hi)))) if len(a) else None
    return dict(n=len(a), nominal=nominal, coverage=cov,
                flag=None if cov is None else ('too_tight' if cov < nominal - tolerance else 'ok'))


def evaluate_bets(df):
    def summary(d):
        if d.empty:
            return dict(n=0, games=0, hit=None, implied=None, hit_minus_implied=None, roi=None)
        hit = float(d.win.mean()); implied = float((1/d.price).mean())
        return dict(n=len(d), games=int(d.event_id.nunique()), hit=hit, implied=implied,
                    hit_minus_implied=hit-implied, roi=float((d.win*d.price-1).mean()))
    r = summary(df)
    b = bootstrap(df.event_id, df.win*df.price-1)
    r.update(roi_ci=b['ci'], p=b['p'])
    recent = summary(df.loc[df.season >= 2025])
    r.update(roi_2025plus=recent['roi'], n_2025plus=recent['n'],
             by_season={str(s):summary(d) for s,d in df.groupby('season')})
    return r


def gap_calibration(df, p_model, p_market, y_side, buckets=(.03,.06,.10,.20,np.inf)):
    p=np.asarray(p_model); m=np.asarray(p_market); y=np.asarray(y_side)
    gap=p-m; rows=[]
    for lo,hi in zip(buckets[:-1], buckets[1:]):
        ix=(gap>=lo)&(gap<hi)
        rows.append(dict(bucket=f'[{lo:.2f},{hi:.2f})', n=int(ix.sum()),
            model=float(p[ix].mean()) if ix.any() else None,
            hit=float(y[ix].mean()) if ix.any() else None,
            market=float(m[ix].mean()) if ix.any() else None,
            roi=float((y[ix]*df.price.to_numpy()[ix]-1).mean()) if ix.any() else None))
    return rows


def proper_scores(y, p, p_ref, games):
    """Delta log loss = model minus reference; negative favors model."""
    y=np.asarray(y)
    def ll(p):
        p=np.clip(p,1e-12,1-1e-12)
        return -(y*np.log(p)+(1-y)*np.log1p(-p))
    delta=ll(p)-ll(p_ref); b=bootstrap(games,delta)
    return dict(n=len(y), delta_logloss=float(delta.mean()) if len(y) else None, ci=b['ci'])


def go_rule(result, q):
    if result.get('games', 0) < MIN_GAMES: return False
    return bool(result['n']>=200 and q<=.10 and result['roi_ci'][0] is not None
                and result['roi_ci'][0]>0 and result['roi_2025plus'] is not None
                and result['roi_2025plus']>0)
