"""Earlier-OOF CDF calibration and conservative, scoped bucket certificates."""
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import norm

from . import VERSION


def fit_cdf(p_over, y_over):
    """One increasing CDF transform for all rungs; never fit two incompatible sides."""
    p = np.clip(np.asarray(p_over, float), 1e-6, 1-1e-6)
    y = np.asarray(y_over, float); z = logit(p)
    if len(y) < 300 or len(np.unique(y)) < 2: return [0., 1.]
    def loss(v):
        a = v[0]+v[1]*z
        return float(np.logaddexp(0, a).sum()-y@a + 10*(v[0]**2+(v[1]-1)**2))
    opt = minimize(loss, [0., 1.], method='L-BFGS-B', bounds=[(-2, 2), (.1, 3)])
    if not opt.success: raise RuntimeError(opt.message)
    return opt.x.tolist()


def transform_mass(mass, coef):
    a, b = coef
    # Transform the CDF, retaining its ordering. For integer lines transform the
    # adjacent CDF values separately, so pushes retain a real probability mass.
    over = expit(a+b*logit(np.clip(mass['win'], 1e-9, 1-1e-9)))
    under = 1-expit(a+b*logit(np.clip(1-mass['loss'], 1e-9, 1-1e-9)))
    push = np.maximum(0, 1-over-under)
    return dict(over=over, under=under, push=push)


def wilson(wins, n, z=1.959963984540054):
    if n <= 0: return [0., 1.]
    p = wins/n; den = 1+z*z/n
    mid = (p+z*z/(2*n))/den
    half = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0, mid-half), min(1, mid+half)]


def metrics(d, p='p'):
    if len(d) == 0: return dict(n=0)
    pp = np.clip(d[p].to_numpy(float), 1e-8, 1-1e-8); y = d.y.to_numpy(float)
    return dict(n=len(d), dates=int(d.date.nunique()), games=int(d.gid.nunique()),
        mean_p=float(pp.mean()), hit=float(y.mean()), wilson95=wilson(float(y.sum()), len(y)),
        brier=float(np.mean((pp-y)**2)), logloss=float(np.mean(-y*np.log(pp)-(1-y)*np.log1p(-pp))))


def risk(row):
    if row.get('total_n', 0) < 10: return 'sparse'
    if row.get('returning') or row.get('team_change') or row.get('role_change'): return 'changed_role'
    if row.get('volatile'): return 'volatile'
    if row.get('bench'): return 'bench'
    if row.get('b2b'): return 'back_to_back'
    return 'stable'


def bucket(p):
    return min(19, max(0, int(math.floor((float(p)+1e-10)*20))))


def certificates(frame, *, min_n=100, min_dates=20, min_games=60, bootstrap=1000):
    """One player-game per cell; report Wilson and date-cluster uncertainty.

    Bonferroni simultaneous Wilson bounds cover all published cells, including
    rejected cells. Approval additionally needs pregame captured venue evidence.
    Synthetic/archived-book distribution checks cannot certify Dabble/Kalshi.
    """
    d = frame.copy(); d['bucket'] = d.p.map(bucket)
    keys = ['sport', 'stat', 'venue', 'kind', 'side', 'risk', 'bucket']
    groups = list(d.groupby(keys, sort=True))
    z = float(norm.ppf(1-.05/(2*max(1, len(groups)))))
    cells = []; rng = np.random.default_rng(20261104)
    for key, g in groups:
        # Rung selection is deterministic and never uses y.
        g = g.assign(distance=(g.p-(key[-1]+.5)/20).abs()).sort_values(['distance','line'])
        g = g.drop_duplicates(['gid','pid'])
        v = dict(zip(keys, key)); v['bucket'] = int(v['bucket'])
        m = metrics(g); ci = wilson(int(g.y.sum()), len(g), z)
        dates = g.groupby('date').y.agg(['sum','size'])
        if len(dates) >= 2:
            ix = rng.integers(0, len(dates), size=(bootstrap, len(dates)))
            hits = dates['sum'].to_numpy()[ix].sum(1)/dates['size'].to_numpy()[ix].sum(1)
            cluster = np.quantile(hits, [.025, .975]).tolist()
        else: cluster = [0., 1.]
        lower = min(ci[0], cluster[0]); rate = math.floor(100*lower)/100
        evidence_ok = m['n'] >= min_n and m['dates'] >= min_dates and m['games'] >= min_games
        calibration_ok = abs(m['mean_p']-m['hit']) <= .03 and m['wilson95'][0] <= m['mean_p'] <= m['wilson95'][1]
        historical_ok = evidence_ok and calibration_ok
        captured = v['venue'] in ('Dabble','Kalshi') and v['kind'] == 'captured'
        reasons = []
        if not evidence_ok: reasons.append('insufficient_independent_history')
        if not calibration_ok: reasons.append('bucket_miscalibrated')
        if not captured: reasons.append('not_captured_target_venue')
        cells.append(dict(v, **m, simultaneous_wilson95=ci, date_bootstrap95=cluster,
            evaluation_through=str(g.date.max()), certified_rate=rate,
            distribution_validated=bool(historical_ok), certified=bool(historical_ok and captured),
            reasons=reasons))
    return dict(version=VERSION, method='95% Wilson; Bonferroni all cells; minimum of simultaneous Wilson and date-bootstrap lower bound',
        min_n=min_n, min_dates=min_dates, min_games=min_games, family_cells=len(cells),
        evaluation_through=str(d.date.max()) if len(d) else None, cells=cells)
