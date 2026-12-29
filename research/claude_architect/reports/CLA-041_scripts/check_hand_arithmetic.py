#!/usr/bin/env python3
"""CLA-041: recompute every hand-computed [C] number in report sections 3-4.

Standard library only. Reads nothing from disk: the quotes below were typed
from grep output of data/odds_api_historical/_probes/ (Shai Gilgeous-Alexander
points, ATL-OKC, tip 2026-12-21T00:10Z). UNTESTED: written in a session where
python3 was refused. Run:  python3 check_hand_arithmetic.py
"""
from statistics import NormalDist, mean, stdev

N = NormalDist()


def raw(a):
    """American odds -> raw implied probability."""
    return -a / (-a + 100.0) if a < 0 else 100.0 / (a + 100.0)


def novig(over, under):
    qo, qu = raw(over), raw(under)
    return qo / (qo + qu), qo + qu - 1.0


SLOPE = 0.040  # probability per point near the median (Bovada 31.5 -> 32.5)

# snapshot -> book -> (line, over, under)
QUOTES = {
    "T-12h": {
        "fanduel": (30.5, -132, 100), "draftkings": (31.5, -105, -121),
        "williamhill_us": (31.5, -112, -120), "betonlineag": (30.5, -127, -102),
    },
    "T-6h": {
        "fanduel": (30.5, -132, 100), "draftkings": (31.5, -117, -109),
        "williamhill_us": (31.5, -112, -120), "betonlineag": (31.5, -108, -120),
        "betmgm": (31.5, -115, -115), "betrivers": (31.5, -118, -114),
        "bovada": (31.5, -120, -110), "fanatics": (31.5, -110, -120),
    },
    "T-2h": {
        "fanduel": (30.5, -125, -102), "draftkings": (31.5, -105, -121),
        "williamhill_us": (31.5, -107, -124), "betonlineag": (30.5, -127, -102),
        "betmgm": (30.5, -125, -105), "betrivers": (31.5, -120, -113),
        "bovada": (31.5, -105, -125), "fanatics": (31.5, -105, -125),
    },
    "T-10m": {
        "fanduel": (31.5, -122, -104), "draftkings": (32.5, -110, -116),
        "williamhill_us": (32.5, -106, -125), "betonlineag": (31.5, -122, -106),
        "betmgm": (31.5, -115, -115), "betrivers": (31.5, -115, -118),
        "bovada": (31.5, -130, 100), "fanatics": (31.5, -120, -110),
    },
}

BOVADA_LADDER_T10M = [  # (rung, over, under)
    (27.5, -290, 210), (28.5, -230, 170), (29.5, -190, 145), (30.5, -160, 120),
    (31.5, -130, 100), (32.5, -110, -120), (33.5, 110, -145), (34.5, 130, -170),
    (35.5, 150, -200), (36.5, 180, -245), (37.5, 210, -290),
]


def medians(snap):
    out = {}
    for book, (line, o, u) in QUOTES[snap].items():
        p, v = novig(o, u)
        out[book] = (line + (p - 0.5) / SLOPE, p, v)
    return out


def main():
    print("== 3.1/3.2 implied medians (report: 31.21, 31.45, 31.13, 31.90) ==")
    per = {}
    for snap in QUOTES:
        m = medians(snap)
        per[snap] = m
        vals = [x[0] for x in m.values()]
        sd = stdev(vals) if len(vals) > 2 else float("nan")
        print(f"{snap:6s} books={len(vals)} cons_mean={mean(vals):.2f} sd={sd:.2f} "
              f"range={max(vals) - min(vals):.2f}")
        for b, (med, p, v) in m.items():
            print(f"   {b:15s} nv_over={p:.4f} overround={100 * v:.2f}% median={med:.2f}")
    print("mean overround T-10m (report 6.69%):",
          f"{100 * mean(x[2] for x in per['T-10m'].values()):.2f}%")
    print("per-book change T-2h -> T-10m:")
    for b in per["T-10m"]:
        print(f"   {b:15s} {per['T-10m'][b][0] - per['T-2h'][b][0]:+.2f}")

    print("\n== 3.3 Bovada ladder ==")
    nv = []
    for rung, o, u in BOVADA_LADDER_T10M:
        p, v = novig(o, u)
        nv.append((rung, p))
        print(f"   {rung:5.1f} nv_over={p:.4f} overround={100 * v:.2f}%")
    (x_lo, p_lo), (x_hi, p_hi) = nv[0], nv[-1]
    sigma = (x_hi - x_lo) / (N.inv_cdf(p_lo) - N.inv_cdf(p_hi))
    mu = x_lo + sigma * N.inv_cdf(p_lo)
    print(f"probit end-rung fit: sigma={sigma:.2f} (report 9.7) median={mu:.2f} (report ~32.4)")
    for k in (25, 20, 15):
        row = []
        for s in (9.7, 8.0):
            z = (32.4 - (k - 0.5)) / s
            row.append((N.cdf(z), 100 * N.pdf(z) / s))
        print(f"   {k}+  sigma9.7={row[0][0]:.3f}  sigma8.0={row[1][0]:.3f}  "
              f"swing={100 * (row[1][0] - row[0][0]):.1f}pp  "
              f"slope pp/pt={row[1][1]:.2f}..{row[0][1]:.2f}")

    print("\n== 4 de-vig error at a true 0.90 floor ==")
    for v in (0.067, 0.041, 0.025):
        prop_q, add_q = 0.90 * (1 + v), 0.90 + v / 2
        e1 = add_q / (1 + v) - 0.90      # book additive, analyst proportional
        e2 = prop_q - v / 2 - 0.90       # book proportional, analyst additive
        print(f"   overround {100 * v:.1f}%: quotes {prop_q:.4f}/{add_q:.4f} "
              f"errors {100 * e1:+.1f}pp / {100 * e2:+.1f}pp")

    print("\n== 4 Kalshi break-even hit rate, fee = 0.07 p (1-p) ==")
    for p in (0.85, 0.90, 0.95, 0.98):
        print(f"   ask {p:.2f}: {100 * (p + 0.07 * p * (1 - p)):.1f}%")

    print("\n== 7.3 power, 95% half-width at p=0.90 ==")
    for n in (1330, 3039, 78, 780, 1708, 17080):
        print(f"   n_eff={n:6d}: +/-{100 * 1.96 * (0.09 / n) ** 0.5:.1f}pp")


if __name__ == "__main__":
    main()
