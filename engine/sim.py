"""Gaussian-copula player distributions with optional additive team totals."""
import json
from pathlib import Path
import numpy as np
from scipy.special import ndtr, ndtri
from scipy.stats import nbinom, norm

CORRELATIONS = Path(__file__).resolve().parents[1] / 'data/parlay_corr_v1.json'


def load_correlations(path=CORRELATIONS):
    return json.loads(Path(path).read_text())['leagues'] if Path(path).exists() else {}


def relationship(a, b):
    if a.get('game') is None or b.get('game') is None:
        return 'UNKNOWN'
    if a['game'] != b['game']:
        return 'XG'
    if a.get('kind') == 'game_total' or b.get('kind') == 'game_total':
        return 'GT'
    same_stat = a.get('stat') is not None and a.get('stat') == b.get('stat')
    if a.get('pid') is not None and a.get('pid') == b.get('pid'):
        return 'LAD' if same_stat else 'SP'
    if a.get('team') is not None and a.get('team') == b.get('team'):
        return 'TM-S' if same_stat else 'TM-D'
    if a.get('opp') is not None and a.get('opp') == b.get('team'):
        return 'OP-S' if same_stat else 'OP-D'
    return 'UNKNOWN'


def nearest_psd(matrix):
    """Eigenvalue clipping and diagonal normalization to a correlation matrix."""
    a = np.asarray(matrix, float)
    if a.ndim != 2 or a.shape[0] != a.shape[1] or not np.isfinite(a).all():
        raise ValueError('finite square correlation matrix required')
    a = (a+a.T)/2
    values, vectors = np.linalg.eigh(a)
    a = (vectors * np.maximum(values, 0)) @ vectors.T
    scale = np.sqrt(np.maximum(np.diag(a), 1e-15))
    a = a / np.outer(scale, scale)
    np.fill_diagonal(a, 1.)
    return a


def correlation_matrix(legs, correlations=None):
    fitted = load_correlations() if correlations is None else correlations
    matrix = np.eye(len(legs)); missing = []
    for i, a in enumerate(legs):
        for j in range(i):
            b = legs[j]; typ = relationship(a, b)
            entry = fitted.get(a.get('sport'), {}).get(typ) if a.get('sport') == b.get('sport') else None
            if typ == 'LAD':
                rho = 1.
            elif entry is not None:
                rho = float(entry['rho'] if isinstance(entry, dict) else entry)
            else:
                rho = 0.
                missing.append((j, i, typ))
            if not np.isfinite(rho) or abs(rho) > 1:
                raise ValueError('invalid fitted rho')
            matrix[i, j] = matrix[j, i] = rho
    repaired = nearest_psd(matrix)
    return repaired, missing, bool(np.max(abs(repaired-matrix), initial=0) > 1e-10)


def distribution(leg):
    mu = float(leg['mu'])
    if not np.isfinite(mu):
        raise ValueError('finite mean required')
    if leg.get('dist', 'nb') == 'normal':
        sd = float(leg['sigma'])
        if not np.isfinite(sd) or sd <= 0:
            raise ValueError('positive sigma required')
        return norm(mu, sd)
    r = float(leg['r'])
    if mu < 0 or not np.isfinite(r) or r <= 0:
        raise ValueError('NB requires mu >= 0, r > 0')
    return nbinom(r, r/(r+mu))


def marginal_probability(leg):
    d = distribution(leg); line = float(leg['line'])
    if leg.get('side', 'over') == 'over':
        return float(d.sf(line))
    if leg.get('side') != 'under':
        raise ValueError('side must be over or under')
    return float(d.cdf(line) if leg.get('dist') == 'normal' else d.cdf(np.ceil(line)-1))


def alt_ladder(leg, strikes):
    """Strict P(X > L); shared physical outcome, no independent ladder draws."""
    d = distribution(leg)
    return {float(line): float(d.sf(line)) for line in strikes}


def simulate(legs, n=200000, seed=None, correlations=None, team_totals=None):
    """Return hits (n, legs), values, p_all, p_k, marginal checks and flags.

    Count hits are strict inequalities; integer pushes count as non-hits (no
    void payout modeled). A leg with calibrated `p` uses a Gaussian hit
    threshold instead of a physical marginal; do not mix it with team totals.
    team_totals: list of {name, players: [column indices], residual: NB/Normal
    parameters}. Residual is independent, representing unlisted players in
    the SAME additive stat/units. This is not a possessions/team-score model.
    """
    legs = list(legs)
    if not legs or n <= 0:
        raise ValueError('legs and positive sample count required')
    matrix, missing, repaired = correlation_matrix(legs, correlations)
    w, v = np.linalg.eigh(matrix)
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n, len(legs))) @ (v*np.sqrt(np.maximum(w, 0))).T
    u = np.clip(ndtr(z), 1e-14, 1-1e-14)
    hits = np.empty_like(z, dtype=bool); values = np.full_like(z, np.nan)
    expected = []
    physical = {}
    for i, leg in enumerate(legs):
        if 'p' in leg:
            p = float(leg['p'])
            if not np.isfinite(p) or not 0 <= p <= 1:
                raise ValueError('probability outside [0,1]')
            # Higher latent physical values mean over hits, lower mean under.
            hits[:, i] = z[:, i] < ndtri(p) if leg.get('side') == 'under' else z[:, i] > ndtri(1-p)
        else:
            key = (leg.get('game'), leg.get('pid'), leg.get('stat'))
            params = (leg.get('dist', 'nb'), leg['mu'], leg.get('r'), leg.get('sigma'))
            if all(x is not None for x in key) and key in physical:
                j, previous = physical[key]
                if params != previous:
                    raise ValueError('same player/stat needs one marginal distribution')
                values[:, i] = values[:, j]
            else:
                values[:, i] = distribution(leg).ppf(u[:, i])
                if all(x is not None for x in key):
                    physical[key] = (i, params)
            p = marginal_probability(leg)
            hits[:, i] = values[:, i] < leg['line'] if leg.get('side') == 'under' else values[:, i] > leg['line']
        expected.append(p)
    totals = {}; team_hits = {}
    for spec in team_totals or []:
        ix = spec['players']
        if not ix or len(set(ix)) != len(ix) or not np.isfinite(values[:, ix]).all():
            raise ValueError('team totals require distinct physical player columns')
        keys = [(legs[i].get('game'), legs[i].get('pid'), legs[i].get('stat')) for i in ix]
        if len(set(keys)) != len(keys):
            raise ValueError('duplicate player/stat in team total')
        if len({(legs[i].get('game'), legs[i].get('team'), legs[i].get('stat')) for i in ix}) != 1:
            raise ValueError('team total players must share game, team and additive stat')
        totals[spec['name']] = values[:, ix].sum(axis=1) + distribution(spec['residual']).rvs(size=n, random_state=rng)
        if 'line' in spec:
            value = totals[spec['name']]
            team_hits[spec['name']] = value < spec['line'] if spec.get('side') == 'under' else value > spec['line']
    expected = np.array(expected); observed = hits.mean(axis=0)
    return dict(hits=hits, values=values, p_all=float(hits.all(axis=1).mean()),
                p_k=np.bincount(hits.sum(axis=1), minlength=len(legs)+1)/n,
                marginal_expected=expected, marginal_simulated=observed,
                marginal_se=np.sqrt(expected*(1-expected)/n), correlation=matrix,
                missing_correlations=missing, psd_repaired=repaired, team_totals=totals, team_hits=team_hits)
