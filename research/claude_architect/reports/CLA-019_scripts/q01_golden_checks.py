"""CLA-019 golden checks. NOT EXECUTED by Claude Architect (the session's permission layer denied
every `python3 <script>` call). Ticket CLA019-T00 asks Freebuff to run this first and diff its output
against the hand-computed values in the CLA-019 report (sections 5-6).

Pure arithmetic. Reads no files, opens no database, makes no network calls.
    python3 research/claude_architect/reports/CLA-019_scripts/q01_golden_checks.py
"""
import json
import math

TABLE16 = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}  # misses -> return multiple


def miss_dist(ps):
    """Poisson-binomial distribution of the number of MISSES for independent legs."""
    dist = [1.0]
    for p in ps:
        nxt = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nxt[k] += v * p
            nxt[k + 1] += v * (1.0 - p)
        dist = nxt
    return dist


def ev(ps, s=1.0, lam=1.0, table=TABLE16):
    """Gross return per $1. s = app all-hit total / table top tier.
    lam=1: partial tiers scale with s (H_prop). lam=0: partial tiers unscaled (H_top)."""
    d = miss_dist(ps)
    top = table[0] * s * d[0]
    part = sum(table[k] * (s ** lam) * d[k] for k in table if k >= 1)
    return top + part


def breakeven(s=1.0, lam=1.0, n=16):
    lo, hi = 0.30, 0.95
    for _ in range(80):
        mid = (lo + hi) / 2
        if ev([mid] * n, s, lam) < 1.0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ols(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = my - b * mx
    sse = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
    sst = sum((y - my) ** 2 for y in ys)
    return a, b, 1 - sse / sst


# First 16 legs of each app-observed slip (research/dabble_tracking/slips/*.json, `decimal` field;
# Dec 11 decimals from the slip .md files). App totals from live_tracker/dabble_entries.json and results_ledger.csv.
SLIPS = {
    '2026-12-08_dabbleA_1530': (300, [1.50, 1.55, 1.47, 1.49, 1.52, 1.50, 1.60, 1.51, 1.52, 1.55, 1.57, 1.62, 1.56, 1.60, 1.59, 1.50]),
    '2026-12-08_dabbleB_1530': (500, [1.54, 1.59, 1.57, 1.51, 1.61, 1.60, 1.55, 1.64, 1.51, 1.66, 1.58, 1.53, 1.59, 1.63, 1.55, 1.61]),
    '2026-12-11_dabble16_1142_A': (1000, [1.62, 1.69, 1.67, 1.61, 1.76, 1.61, 1.61, 1.65, 1.62, 1.65, 1.67, 1.61, 1.63, 1.71, 1.77, 1.68]),
    '2026-12-11_dabble16_1142_B': (4500, [1.69, 1.69, 1.78, 1.88, 1.83, 1.83, 1.78, 1.71, 1.84, 1.68, 1.75, 1.81, 1.80, 1.90, 1.83, 1.83]),
}
HELD_1255 = [1.82, 1.76, 1.76, 1.76, 1.77, 1.76, 1.81, 1.76, 1.78, 1.77, 1.81, 1.77, 1.77, 1.77, 1.82, 1.81]

if __name__ == '__main__':
    out = {}
    out['G_equal_p'] = {f'{p:.3f}': round(ev([p] * 16), 4)
                        for p in (0.50, 0.52, 0.53, 0.55, 0.56, 0.565, 0.58, 0.60, 0.62, 0.65, 0.70)}
    out['report_G_hand'] = {'0.500': 0.5297, '0.520': 0.8182, '0.530': 1.0186, '0.550': 1.5834, '0.560': 1.9764,
                            '0.565': 2.2087, '0.580': 3.0840, '0.600': 4.8145, '0.620': 7.5061, '0.650': 14.523,
                            '0.700': 42.47}
    out['breakeven_H_prop'] = {str(s): round(breakeven(s), 4) for s in (1.0, 0.7, 0.45, 0.40, 0.10, 0.05, 0.03, 0.0197)}
    out['breakeven_H_top'] = {str(s): round(breakeven(s, lam=0.0), 4) for s in (0.45, 0.10, 0.05, 0.03)}
    out['min_app_total_for_EV1_H_prop'] = {f'{p:.3f}': round(10000 / ev([p] * 16)) for p in
                                           (0.53, 0.55, 0.56, 0.565, 0.58, 0.60, 0.62, 0.65, 0.70)}
    eps = 1e-4
    out['kappa_per_leg'] = {f'{p:.2f}': round((math.log(ev([p + eps] * 16)) - math.log(ev([p - eps] * 16))) / (2 * eps) / 16, 4)
                            for p in (0.50, 0.55, 0.60, 0.65)}
    xs = [sum(math.log(d) for d in ds) / 16 for _, ds in SLIPS.values()]
    ys = [math.log(m / 10000.0) / 16 for m, _ in SLIPS.values()]
    a, b, r2 = ols(xs, ys)
    out['aggregator_fit'] = dict(intercept=round(a, 4), slope=round(b, 4), r2=round(r2, 4), d0=round(math.exp(-a / b), 4),
                                 points={k: dict(mean_ln_dec=round(x, 5), mean_ln_mu=round(y, 5),
                                                 pred_total=round(10000 * math.exp(16 * (a + b * x))), app_total=SLIPS[k][0])
                                         for k, x, y in zip(SLIPS, xs, ys)})
    xh = sum(math.log(d) for d in HELD_1255) / 16
    out['held_1255'] = dict(mean_ln_dec=round(xh, 5), predicted_app_total=round(10000 * math.exp(16 * (a + b * xh))),
                            product_estimator_total=round(7000 * 0.8 ** 16, 1))
    print(json.dumps(out, indent=1))
