#!/usr/bin/env python3
"""CLA-065 closed-form checks. Standard library only; reads no files; opens no database.

NOT EXECUTED when the report was written (python3 was denied in that run).
Every value in the report marked [mine] was worked by hand; this script recomputes them.
A line ending MISMATCH means the report's hand value is wrong.

Run:  python3 -I q01_survival_checks.py
"""
import math


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def check(label, got, want, tol):
    ok = abs(got - want) <= tol
    print(f"{label:<62} got {got:.5f}  report {want:.5f}  {'ok' if ok else 'MISMATCH'}")
    return ok


def wilson_lcb(k, n, z=1.959964):
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half


def blowout(spread, sd, edge):
    mean = -spread
    cdf = lambda x: phi((x - mean) / sd)
    return cdf(-edge) + 1 - cdf(edge)


def main():
    bad = 0

    print("== Section 3: survival p^n ==")
    table = {
        0.80: (0.02815, 0.01153, 0.000792, 0.00001427),
        0.89: (0.1550, 0.0972, 0.0240, 0.00295),
        0.92: (0.2634, 0.1887, 0.0694, 0.01547),
        0.95: (0.4401, 0.3585, 0.1937, 0.0769),
    }
    for p, wants in table.items():
        for n, want in zip((16, 20, 32, 50), wants):
            bad += not check(f"{p}^{n}", p ** n, want, max(5e-4, want * 0.01))

    print("== Section 3: multiplier from +1 pp per leg ==")
    mult = {0.80: (1.220, 1.282, 1.488, 1.861), 0.90: (1.193, 1.247, 1.424, 1.738)}
    for p, wants in mult.items():
        for n, want in zip((16, 20, 32, 50), wants):
            bad += not check(f"(({p}+0.01)/{p})^{n}", ((p + 0.01) / p) ** n, want, 0.005)

    print("== Section 3: cross-checks of quoted figures ==")
    cc = [
        ("CLA-002 (0.89/0.90)^10", (0.89 / 0.90) ** 10, 0.894, 0.002),
        ("CLA-002 (0.89/0.90)^25", (0.89 / 0.90) ** 25, 0.756, 0.002),
        ("CLA-016 (0.892/0.925)^50", (0.892 / 0.925) ** 50, 0.162, 0.003),
        ("CLA-007 0.921^20", 0.921 ** 20, 0.193, 0.003),
        ("CLA-007 0.947^20", 0.947 ** 20, 0.337, 0.003),
        ("CLA-007 0.921^40", 0.921 ** 40, 0.037, 0.003),
        ("CLA-007 0.947^40", 0.947 ** 40, 0.113, 0.003),
        ("CLA-007 0.863^24", 0.863 ** 24, 0.0291, 0.001),
        ("CLA-007 0.799^24", 0.799 ** 24, 0.0046, 0.0003),
        ("CLA-037 0.884^6", 0.884 ** 6, 0.477, 0.002),
        ("CLA-037 0.897^12", 0.897 ** 12, 0.271, 0.003),
        ("CLA-031 (0.953/0.979)^30", (0.953 / 0.979) ** 30, 0.446, 0.004),
        ("CLA-019 1.0137^16", 1.0137 ** 16, 1.243, 0.004),
        ("CLA-017 0.85/0.8227", 0.85 / 0.8227, 1.033, 0.001),
        ("Sec 0/3: 0.925^20 believed", 0.925 ** 20, 0.210, 0.002),
        ("Sec 0/3: 0.89^20 true", 0.89 ** 20, 0.097, 0.002),
        ("Sec 3: (0.89/0.925)^20", (0.89 / 0.925) ** 20, 0.46, 0.01),
        ("Sec 4 XB-01: (0.791/0.85) one leg", 0.791 / 0.85, 0.93, 0.005),
        ("Sec 4 XB-24: 0.825/0.911", 0.825 / 0.911, 0.91, 0.006),
    ]
    for label, got, want, tol in cc:
        bad += not check(label, got, want, tol)

    print("== Section 6.4: Wilson lower bound, 0.90-0.95 bin (231 of 259 ~ 0.892) ==")
    bad += not check("Wilson 95% LCB at hit 0.892, n 259", wilson_lcb(0.892 * 259, 259), 0.848, 0.003)
    bad += not check("LCB + 2 pp", wilson_lcb(0.892 * 259, 259) + 0.02, 0.868, 0.003)

    print("== Section 6.5: blowout probabilities ==")
    bad += not check("current, spread 0 (sd 12, edge 15)", blowout(0, 12.0, 15.0), 0.2113, 0.002)
    bad += not check("current, spread -10", blowout(-10, 12.0, 15.0), 0.357, 0.003)
    bad += not check("proposed, spread 0 (sd 13.5, edge 14.5)", blowout(0, 13.5, 14.5), 0.283, 0.002)
    bad += not check("proposed, spread -10", blowout(-10, 13.5, 14.5), 0.404, 0.003)
    bad += not check("proposed, spread -9.5 (must be < 0.40)", blowout(-9.5, 13.5, 14.5), 0.393, 0.004)
    bad += not check("proposed, spread -7.5 (about 0.35)", blowout(-7.5, 13.5, 14.5), 0.354, 0.004)

    print("== Section 6.8 / 8.4: Dabble ==")
    bad += not check("0.563^16", 0.563 ** 16, 1.02e-4, 5e-6)
    bad += not check("0.631^16", 0.631 ** 16, 6.3e-4, 3e-5)
    bad += not check("0.06% of $557.99", 0.0006 * 557.99, 0.33, 0.01)

    print("== Section 7 item 15: credits (millions) ==")
    asks = 2.26 + 0.42 + 1.0 + 0.072 + 0.107 + 0.079
    bad += not check("sum of requests", asks, 3.94, 0.01)
    bad += not check("plus 60-second pilot month", asks + 0.72, 4.66, 0.01)

    print()
    print("ALL OK" if not bad else f"{bad} MISMATCH line(s): correct the report before relying on those figures")


if __name__ == "__main__":
    main()
