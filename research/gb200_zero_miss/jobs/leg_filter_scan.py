#!/usr/bin/env python3
"""GB-200 leg-filter discovery for the 80-95% band on real Kalshi legs (research only).

Discovery: distinct decided real-ticket legs placed 2026-10-21 .. 2026-12-27 (is_holdout == 0).
Holdout: placed 2026-12-28 .. 2026-12-29, scored once after filters are frozen.
Sports kept separate. Only pregame-knowable features are used as filters.
Outputs: outputs/leg_filter_scan_<sport>.csv, outputs/leg_filter_rules.json
"""
import itertools, json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
OUT = BASE / "outputs"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(200)

d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.price >= 0.80) & (d.price < 0.95)].copy()
d["mp"] = d.cal_p.fillna(d.model_p)
d["gap"] = d.mp - d.price
d["band"] = pd.cut(d.price, [0.80, 0.85, 0.90, 0.95], right=False).astype(str)
d["live_s"] = d.live.map({True: "live", False: "pregame"}).fillna("unk")
d["prot_s"] = d.prot.map({True: "prot", False: "unprot"}).fillna("unk")
d["lead_b"] = pd.cut(d.lead_h, [-1e9, 0, 1, 3, 8, 24, 1e9], labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str)
d["rest_b"] = d.rest_days.map(lambda x: "unk" if pd.isna(x) else ("b2b" if x <= 1 else ("2d" if x == 2 else "3d+")))
d["spread_b"] = pd.cut(d.abs_spread, [-0.01, 3, 6, 9, 13, 100], labels=["0-3", "3-6", "6-9", "9-13", "13+"]).astype(str)
d["l5min_b"] = pd.cut(d.base_l5_min, [0, 15, 20, 25, 30, 34, 60], labels=["<15", "15-20", "20-25", "25-30", "30-34", "34+"]).astype(str)
d["start_b"] = pd.cut(d.base_start_rate_l10, [-0.01, 0.01, 0.5, 0.99, 1.0], labels=["never", "sometimes", "mostly", "always"]).astype(str)
d["dnp_b"] = d.base_dnp_l5.map(lambda x: "unk" if pd.isna(x) else ("0" if x == 0 else "1+"))
d["gap_b"] = pd.cut(d.gap, [-1e9, -0.10, -0.05, -0.02, 0.0, 0.02, 0.05, 1e9],
                    labels=["<-10", "-10..-5", "-5..-2", "-2..0", "0..2", "2..5", "5+"]).astype(str)
d.loc[d.mp.isna(), "gap_b"] = "no_model"
d["model_b"] = pd.cut(d.mp, [0, 0.8, 0.85, 0.9, 0.95, 1.01], right=False, labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
d.loc[d.mp.isna(), "model_b"] = "no_model"
d["ha"] = d.home_away.fillna("unk")
d["opp_b2b_s"] = d.opp_b2b.map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
d["period_s"] = d.period.fillna("unk")

FEATS = ["band", "mtype", "side", "live_s", "prot_s", "lead_b", "rest_b", "spread_b", "l5min_b", "start_b", "dnp_b",
         "gap_b", "model_b", "ha", "opp_b2b_s", "period_s"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / den, (c + m) / den)


def boot_edge(g, B=2000):
    """cluster bootstrap by placed_date of hit - price."""
    gg = g.groupby("placed_date").apply(lambda x: pd.Series({"s": (x.hit - x.price).sum(), "n": len(x)}), include_groups=False)
    m = len(gg)
    if m < 3:
        return np.nan, np.nan, np.nan
    idx = rng.integers(0, m, size=(B, m))
    bs = gg.s.values[idx].sum(1) / gg.n.values[idx].sum(1)
    return float(np.quantile(bs, 0.05)), float(np.quantile(bs, 0.95)), float((bs <= 0).mean())


def bh(p, q=0.10):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return np.array([], bool)
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    out = np.zeros(n, bool)
    out[o[:k]] = True
    return out


all_rules = {}
for sport in ["nba", "nhl", "cbb", "nfl", "cfb"]:
    s = d[d.sport == sport]
    disc = s[s.is_holdout == 0]
    if len(disc) < 50:
        continue
    base_hit, base_price = disc.hit.mean(), disc.price.mean()
    rows = []
    combos = [(f,) for f in FEATS] + list(itertools.combinations(FEATS, 2))
    for combo in combos:
        for kv, g in disc.groupby(list(combo), observed=True):
            kv = kv if isinstance(kv, tuple) else (kv,)
            if any(str(v) in ("unk", "nan", "None") for v in kv):
                continue
            n = len(g)
            if n < 30:
                continue
            k = int(g.hit.sum())
            lo, hi = wilson(k, n)
            rows.append({"sport": sport, "cell": "|".join(f"{c}={v}" for c, v in zip(combo, kv)), "depth": len(combo),
                         "n": n, "hits": k, "hit": k / n, "price": g.price.mean(), "edge": k / n - g.price.mean(),
                         "wilson_lo": lo, "wilson_hi": hi, "dates": g.placed_date.nunique()})
    R = pd.DataFrame(rows)
    if R.empty:
        continue
    # date-clustered bootstrap only for cells that look interesting (saves time)
    R["boot_p_edge_le0"] = np.nan
    R["boot_edge_lo90"] = np.nan
    R["resid_vs_sport"] = R.hit - base_hit
    R.to_csv(OUT / f"leg_filter_scan_{sport}.csv", index=False)
    print(sport, "disc n", len(disc), "hit", round(base_hit, 4), "price", round(base_price, 4), "cells", len(R))

# baseline by band
print(d.groupby(["is_holdout", "sport", "band"]).agg(n=("hit", "size"), hit=("hit", "mean"), price=("price", "mean")).round(4).to_string())
