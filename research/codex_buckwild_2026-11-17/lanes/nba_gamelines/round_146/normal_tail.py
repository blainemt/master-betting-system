"""Exact marginal Gaussian score tails; no data access or order capability."""
import math
import numpy as np
from scipy.special import log_ndtr, ndtr

VECTORS = {'home_margin': (1., -1.), 'total': (1., 1.),
           'home_total': (1., 0.), 'away_total': (0., 1.)}


def normal_tail(means, covariance, kind, strike):
    """Strict > YES, equality in NO. Stable log tails; singular matrices allowed.

    Inputs, normality, settlement and quote provenance are caller assumptions.
    Probability can underflow; log probability remains usable in extreme tails.
    """
    if kind not in VECTORS:
        raise ValueError('unsupported kind')
    if isinstance(strike, bool) or not isinstance(strike, (int, float)) or not math.isfinite(strike):
        raise ValueError('strike must be finite')
    try:
        mu = np.asarray(means, dtype=float)
        cov = np.asarray(covariance, dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError('invalid means or covariance') from exc
    if mu.shape != (2,) or cov.shape != (2, 2) or not np.isfinite(mu).all() or not np.isfinite(cov).all():
        raise ValueError('expected finite 2-vector and 2x2 covariance')
    tolerance = 1e-12 * max(1., float(np.max(np.abs(cov))))
    if not np.allclose(cov, cov.T, rtol=0, atol=tolerance):
        raise ValueError('covariance must be symmetric')
    cov = (cov + cov.T) / 2
    if np.linalg.eigvalsh(cov)[0] < -tolerance:
        raise ValueError('covariance must be positive semidefinite')
    v = np.asarray(VECTORS[kind])
    with np.errstate(over='ignore', invalid='ignore'):
        mean = float(v @ mu)
        variance = float(v @ cov @ v)
    if not math.isfinite(mean) or not math.isfinite(variance):
        raise ValueError('projection overflow')
    if variance < -2 * tolerance:
        raise ValueError('negative projected variance')
    variance = max(0., variance)
    if variance == 0:
        yes = float(mean > strike)
        return {'mean': mean, 'variance': variance, 'yes': yes, 'no': 1. - yes,
                'log_yes': 0. if yes else -math.inf,
                'log_no': -math.inf if yes else 0.}
    z = (strike - mean) / math.sqrt(variance)
    if not math.isfinite(z):
        raise ValueError('standardized strike overflow')
    return {'mean': mean, 'variance': variance,
            'yes': float(ndtr(-z)), 'no': float(ndtr(z)),
            'log_yes': float(log_ndtr(-z)), 'log_no': float(log_ndtr(z))}
