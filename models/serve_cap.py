"""Probability bounds for paper-facing single-leg model estimates."""
import math


def cap_served_p(p, lo=0.01, hi=0.99):
    """Clamp a finite probability; reject malformed values and invalid bounds."""
    p = float(p)
    if not all(math.isfinite(x) for x in (p, lo, hi)):
        raise ValueError("probability and bounds must be finite")
    if not 0 <= lo <= hi <= 1 or not 0 <= p <= 1:
        raise ValueError("probability and bounds must be in [0, 1]")
    return min(hi, max(lo, p))


def serve_p_or_nan(p):
    """Treat extreme PMF estimates as missing."""
    p = float(p)
    if not math.isfinite(p) or not 0 <= p <= 1:
        raise ValueError("probability must be finite and in [0, 1]")
    return float('nan') if p <= 0.05 or p >= 0.95 else p


def serve_p_or_none(p):
    value = serve_p_or_nan(p)
    return None if math.isnan(value) else value
