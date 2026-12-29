"""Scout exploratory, read-only: NBA starter rebound and assist floor rates
by prior-mean tier, versus the 10+ points floors already logged in #162/#163.

Uses data/nba_factors/player_features.pkl, seasons 2023-2025 only (season 2026
has 41 rows and is held out). Same starter filter as #163: starter==1, dnp==0,
min>0, 10-game EWM minutes >= 28, >= 10 prior games for the relevant stat.

Not preregistered. Ex-post |final margin| is not known pregame. No lines attached.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from pathlib import Path
from math import sqrt

OUT = Path("research/web_scout/nba_reb_ast_floor_vs_pts_2026-12-03.out.txt")

def wilson(k, n, z=1.96):
    if n <= 0:
        return (np.nan, np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return (p, mid - half, mid + half)

def pois_sf(k, lam):
    """P(X >= k) for X ~ Poisson(lam)."""
    # survival including k: 1 - cdf(k-1)
    if k <= 0:
        return 1.0
    # use scipy if present, else poisson via numpy
    try:
        from scipy.stats import poisson
        return float(poisson.sf(k - 1, lam))
    except Exception:
        # recursive pmf sum
        # P(X <= k-1)
        # use log, but for small k it's fine
        from math import exp, log
        # cdf via successive terms
        t = exp(-lam)
        s = t
        for i in range(1, k):
            t *= lam / i
            s += t
        return max(0.0, min(1.0, 1.0 - s))

def fmt_rate(k, n):
    p, lo, hi = wilson(k, n)
    return f"{p:.3f} (n={n:,}; Wilson 95% {lo:.3f}-{hi:.3f})"

def main():
    lines = []
    def pr(*a):
        s = " ".join(str(x) for x in a)
        print(s)
        lines.append(s)

    p = pd.read_pickle("data/nba_factors/player_features.pkl")
    pr("raw shape", p.shape, "seasons", sorted(p.season.unique()), "date", p.date.min(), p.date.max())
    p = p[(p.dnp == 0) & (p.starter == 1) & (p["min"] > 0) & p.min_ewm10.notna()].copy()
    p = p[p.season.isin([2023, 2024, 2025])].copy()
    p["am"] = p.margin.abs()
    p = p.sort_values(["pid", "date"])
    for col in ("pts", "reb", "ast"):
        p[f"{col}_prior"] = p.groupby("pid")[col].transform(
            lambda s: s.shift(1).expanding(min_periods=10).mean()
        )
    base = p[(p.min_ewm10 >= 28)].copy()
    pr("starters min_ewm10>=28 seasons 2023-25:", len(base),
       "by season", base.groupby("season").size().to_dict())
    pr("share |margin|>=15:", round(float((base.am >= 15).mean()), 3),
       "n", int((base.am >= 15).sum()))

    # ---- unmatched overall floors (same as prior script, but 2026 dropped) ----
    pr("\n=== OVERALL floors, starters min_ewm10>=28, no prior-mean filter, 2023-25 ===")
    for col, ks in (("pts", [10, 15]), ("reb", [4, 6, 8, 10]), ("ast", [3, 4, 6, 8, 10])):
        for k in ks:
            h = (base[col] >= k).astype(int)
            big = base.am >= 15
            pr(f"{col}>={k}: overall {h.mean():.3f} n={len(base)}; "
               f"|m|>=15 {h[big].mean():.3f} n={int(big.sum())}; "
               f"|m|<15 {h[~big].mean():.3f}; "
               f"haircut_pp={(h[big].mean()-h[~big].mean())*100:.1f}")

    # ---- tier tables ----
    specs = {
        "pts": {
            "tiers": [(14, 18), (18, 22), (22, 26), (26, 50)],
            "ks": [10, 15, 20],
        },
        "reb": {
            "tiers": [(4, 6), (6, 8), (8, 10), (10, 12), (12, 30)],
            "ks": [4, 6, 8, 10],
        },
        "ast": {
            "tiers": [(3, 5), (5, 7), (7, 9), (9, 20)],
            "ks": [3, 4, 6, 8, 10],
        },
    }

    pr("\n=== TIER tables (prior expanding mean, min 10 games; min_ewm10>=28) ===")
    # also collect rows for later 80% band summary
    rows = []
    for stat, spec in specs.items():
        pr(f"\n-- {stat} --")
        q = base[base[f"{stat}_prior"].notna()].copy()
        pr(f"rows with prior {stat}:", len(q))
        for lo, hi in spec["tiers"]:
            s = q[(q[f"{stat}_prior"] >= lo) & (q[f"{stat}_prior"] < hi)]
            lam = float(s[f"{stat}_prior"].mean()) if len(s) else np.nan
            realized = float(s[stat].mean()) if len(s) else np.nan
            pr(f"\nprior {stat} {lo}-{hi}: n={len(s)} mean_prior={lam:.2f} mean_realized={realized:.2f} "
               f"seasons={s.groupby('season').size().to_dict() if len(s) else {}}")
            big = s.am >= 15
            for k in spec["ks"]:
                hits = (s[stat] >= k)
                p_all, lo_ci, hi_ci = wilson(int(hits.sum()), len(s))
                p_big = float(hits[big].mean()) if big.any() else np.nan
                p_cl = float(hits[~big].mean()) if (~big).any() else np.nan
                pois = pois_sf(k, lam) if np.isfinite(lam) else np.nan
                pr(f"  P({stat}>={k})={p_all:.3f} Wilson {lo_ci:.3f}-{hi_ci:.3f}; "
                   f"|m|>=15 {p_big:.3f} n={int(big.sum())}; |m|<15 {p_cl:.3f}; "
                   f"haircut_pp={(p_big-p_cl)*100 if np.isfinite(p_big) and np.isfinite(p_cl) else np.nan:.1f}; "
                   f"Poisson(lam={lam:.2f})={pois:.3f}; emp-Poisson_pp={(p_all-pois)*100 if np.isfinite(pois) else np.nan:.1f}")
                # by season
                seas = {}
                for yr, g in s.groupby("season"):
                    seas[int(yr)] = round(float((g[stat] >= k).mean()), 3)
                pr(f"    by season: {seas}")
                rows.append(dict(stat=stat, lo=lo, hi=hi, k=k, n=len(s),
                                 p=p_all, lo_ci=lo_ci, hi_ci=hi_ci,
                                 p_big=p_big, p_cl=p_cl, n_big=int(big.sum()),
                                 lam=lam, pois=pois, seas=seas))

    # ---- 80% and 90% bands ----
    pr("\n=== Combinations that clear raw 80% / 90% (Wilson lower bound also noted) ===")
    df = pd.DataFrame(rows)
    for thresh, label in ((0.80, "80%"), (0.90, "90%")):
        pr(f"\nRaw rate >= {label}:")
        sub = df[df.p >= thresh].sort_values(["stat", "k", "lo"])
        if sub.empty:
            pr("  (none)")
            continue
        for r in sub.itertuples():
            pr(f"  {r.stat}>={int(r.k)} | prior {int(r.lo)}-{int(r.hi)}: "
               f"p={r.p:.3f} n={int(r.n)} Wilson [{r.lo_ci:.3f},{r.hi_ci:.3f}] "
               f"blowout {r.p_big:.3f} close {r.p_cl:.3f} "
               f"Poisson {r.pois:.3f} seasons={r.seas}")

    pr("\nWilson lower bound >= 0.80 (safer 80% band):")
    sub = df[df.lo_ci >= 0.80].sort_values(["stat", "k", "lo"])
    for r in sub.itertuples():
        pr(f"  {r.stat}>={int(r.k)} | prior {int(r.lo)}-{int(r.hi)}: "
           f"p={r.p:.3f} n={int(r.n)} Wilson [{r.lo_ci:.3f},{r.hi_ci:.3f}] "
           f"blowout {r.p_big:.3f}")
    pr("\nWilson lower bound >= 0.80 FAILED but raw p>=0.80 (too noisy or just over the line):")
    sub = df[(df.p >= 0.80) & (df.lo_ci < 0.80)].sort_values(["stat", "k", "lo"])
    for r in sub.itertuples():
        pr(f"  {r.stat}>={int(r.k)} | prior {int(r.lo)}-{int(r.hi)}: "
           f"p={r.p:.3f} n={int(r.n)} Wilson [{r.lo_ci:.3f},{r.hi_ci:.3f}]")

    # ---- matched-band blowout haircut: cells with raw p in [0.80, 0.95] ----
    pr("\n=== Blowout haircut for cells with raw p in [0.80, 0.95] ===")
    band = df[(df.p >= 0.80) & (df.p <= 0.95)].copy()
    band["hair"] = (band.p_big - band.p_cl) * 100
    for stat, g in band.groupby("stat"):
        w = g.n / g.n.sum()
        pr(f"{stat}: n_cells={len(g)} total_n={int(g.n.sum())} "
           f"mean haircut_pp (n-weighted)={float(np.average(g.hair, weights=g.n)):.2f} "
           f"unweighted={g.hair.mean():.2f}")
        for r in g.itertuples():
            pr(f"  {r.stat}>={int(r.k)} prior {int(r.lo)}-{int(r.hi)}: haircut_pp={r.hair:.1f} "
               f"(blow {r.p_big:.3f} vs close {r.p_cl:.3f}, raw {r.p:.3f}, n={int(r.n)})")

    # ---- Poisson calibration summary: emp - Poisson at the 80%+ cells ----
    pr("\n=== Empirical minus Poisson at raw p>=0.80 cells (negative = overdispersed / less reliable than Poisson) ===")
    hi = df[df.p >= 0.80].copy()
    hi["gap_pp"] = (hi.p - hi.pois) * 100
    for stat, g in hi.groupby("stat"):
        pr(f"{stat}: n-weighted emp-Poisson_pp={float(np.average(g.gap_pp, weights=g.n)):.2f} "
           f"cells={len(g)}")
        for r in g.itertuples():
            pr(f"  {r.stat}>={int(r.k)} prior {int(r.lo)}-{int(r.hi)}: emp {r.p:.3f} vs Poisson {r.pois:.3f} "
               f"gap_pp={(r.p-r.pois)*100:.1f}")

    # ---- Same-player comparison: among 18-22 ppg starters, reb/ast floor rates ----
    pr("\n=== Cross-stat on the #163 18-22 ppg cohort (and 14-18 / 22-26) ===")
    q = base[base.pts_prior.notna()].copy()
    for lo, hi in [(14, 18), (18, 22), (22, 26), (26, 50)]:
        s = q[(q.pts_prior >= lo) & (q.pts_prior < hi)]
        pr(f"\nprior pts {lo}-{hi}: n={len(s)} mean pts/reb/ast prior="
           f"{s.pts_prior.mean():.1f}/{s.reb_prior.mean():.1f}/{s.ast_prior.mean():.1f}")
        for col, ks in (("pts", [10]), ("reb", [4, 6, 8]), ("ast", [3, 4, 6])):
            for k in ks:
                pr(f"  P({col}>={k})={(s[col]>=k).mean():.3f}")

    # ---- Minutes-conditioned: does reb/ast need the same 28-min cutoff? brief ----
    pr("\n=== Sensitivity: min_ewm10 >= 24 vs >= 28 vs >= 32, selected 80%-candidate cells ===")
    p_all = p[p.season.isin([2023, 2024, 2025])].copy()
    candidates = [
        ("reb", 6, 8, 6),
        ("reb", 8, 10, 6),
        ("reb", 8, 10, 8),
        ("reb", 10, 12, 8),
        ("ast", 5, 7, 4),
        ("ast", 7, 9, 4),
        ("ast", 7, 9, 6),
        ("pts", 18, 22, 10),
        ("pts", 14, 18, 10),
    ]
    for mincut in (24, 28, 32):
        pr(f"\nmin_ewm10>={mincut}:")
        b = p_all[(p_all.min_ewm10 >= mincut) & p_all.min_ewm10.notna()]
        for stat, lo, hi, k in candidates:
            s = b[(b[f"{stat}_prior"] >= lo) & (b[f"{stat}_prior"] < hi)]
            if len(s) == 0:
                pr(f"  {stat}>={k} prior {lo}-{hi}: n=0")
                continue
            pr(f"  {stat}>={k} prior {lo}-{hi}: {(s[stat]>=k).mean():.3f} n={len(s)}")

    text = "\n".join(lines) + "\n"
    OUT.write_text(text)
    pr("wrote", OUT)

if __name__ == "__main__":
    main()
