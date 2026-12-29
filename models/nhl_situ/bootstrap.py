"""Memory-bounded cluster sufficient-statistic bootstrap; no network or writes."""
import numpy as np


def sums_draws(values, clusters, rng, b=2000):
    values = np.asarray(values, float)
    _, codes = np.unique(np.asarray(clusters), return_inverse=True)
    sums = np.zeros((codes.max() + 1, values.shape[1]))
    np.add.at(sums, codes, values)
    out = []
    for start in range(0, b, 32):
        ix = rng.integers(0, len(sums), (min(32, b-start), len(sums)))
        out.append(sums[ix].sum(axis=1))
    return np.concatenate(out)


def corr_from_sums(v):
    n, sx, sy, sxx, syy, sxy = np.asarray(v).T
    den = np.sqrt(np.maximum(sxx-sx*sx/n, 0)*np.maximum(syy-sy*sy/n, 0))
    return np.divide(sxy-sx*sy/n, den, out=np.zeros_like(den), where=den>0)


def tail(draws, estimate, two_sided=False):
    null = np.asarray(draws) - estimate
    count = (np.abs(null) >= abs(estimate)).sum() if two_sided else (null >= estimate).sum()
    return float((count + 1)/(len(null) + 1))
