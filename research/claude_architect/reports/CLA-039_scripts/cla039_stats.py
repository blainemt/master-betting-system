#!/usr/bin/env python3
"""CLA-039 shared stats helpers: Wilson / Jeffreys intervals and beta-binomial empirical-Bayes shrinkage."""
import math

from scipy.stats import beta

Z = 1.959964


def wilson(k, n, z=Z):
    if n <= 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def jeffreys(k, n, a=0.05):
    if n <= 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta.ppf(a / 2, k + 0.5, n - k + 0.5)
    hi = 1.0 if k == n else beta.ppf(1 - a / 2, k + 0.5, n - k + 0.5)
    return (float(lo), float(hi))


def eb_prior_strength(cells):
    """cells: list of (k, n). Method-of-moments beta-binomial prior strength m (pseudo-count) and pooled mean p0."""
    cells = [(k, n) for k, n in cells if n > 0]
    N = sum(n for _, n in cells)
    K = sum(k for k, _ in cells)
    if N == 0:
        return float("nan"), float("inf")
    p0 = K / N
    C = len(cells)
    if C < 2 or p0 in (0.0, 1.0):
        return p0, float("inf")
    ss = sum(n * (k / n - p0) ** 2 for k, n in cells)
    denom = N - sum(n * n for _, n in cells) / N
    s2 = (ss - (C - 1) * p0 * (1 - p0)) / denom if denom > 0 else 0.0
    if s2 <= 0:
        return p0, float("inf")
    m = p0 * (1 - p0) / s2 - 1
    return p0, max(m, 1.0)


def shrink(k, n, p0, m):
    if math.isinf(m):
        return p0
    return (k + m * p0) / (n + m)


def row(label, k, n, p0=None, m=None):
    lo, hi = wilson(k, n)
    jl, jh = jeffreys(k, n)
    d = {"cell": label, "k": int(k), "n": int(n), "rate": (k / n if n else None),
         "wilson_lo": lo, "wilson_hi": hi, "jeff_lo": jl, "jeff_hi": jh}
    if p0 is not None:
        d["shrunk"] = shrink(k, n, p0, m)
    return d


def fmt(d):
    r = d["rate"]
    s = "%-34s k=%5d n=%7d rate=%7.3f%% W95=[%6.3f,%6.3f] J95=[%6.3f,%6.3f]" % (
        d["cell"], d["k"], d["n"], 100 * (r or 0), 100 * d["wilson_lo"], 100 * d["wilson_hi"],
        100 * d["jeff_lo"], 100 * d["jeff_hi"])
    if "shrunk" in d:
        s += " EB=%6.3f%%" % (100 * d["shrunk"])
    return s


def table(title, df, col, ev, out, order=None):
    """Print + collect a one-way table of event rate `ev` (bool col) by `col`, with EB shrinkage across the cells."""
    g = df.groupby(col, observed=True)[ev].agg(["sum", "count"])
    cells = [(int(r["sum"]), int(r["count"])) for _, r in g.iterrows()]
    p0, m = eb_prior_strength(cells)
    print("\n## %s | event=%s | pooled=%.3f%% | EB prior strength m=%s" % (
        title, ev, 100 * p0, ("inf" if math.isinf(m) else "%.0f" % m)))
    keys = list(g.index) if order is None else [k for k in order if k in g.index]
    rows = []
    for key in keys:
        d = row(str(key), g.loc[key, "sum"], g.loc[key, "count"], p0, m)
        rows.append(d)
        print(fmt(d))
    out.append({"title": title, "event": ev, "by": str(col), "pooled": p0,
                "eb_m": (None if math.isinf(m) else m), "rows": rows})
