#!/usr/bin/env python3
"""GB200-030 — NFL F_submarkets (refill pass 1).

NFL only. Research only. No DB writes, no bets, no orders, no git operations.
Universes (all NFL, never pooled with other sports):
  U1 = real_distinct_legs.parquet, NFL, price 0.80-0.95 (real Kalshi ticket legs).
       Discovery = is_holdout==0; holdout = is_holdout==1 (placed >= 2026-12-28).
  U2 = kalshi_legs_85_95.csv.gz, NFL (real Kalshi pregame asks 85-95c, no holdout rows).
  U3 = fs_parlay_legs.parquet, NFL, ask 0.80-0.95 (book_contract consensus; supporting only).

New F_submarkets dimensions (not identical to prior lane tests):
  - line / alt-line depth by series/stat family x side (obscure deep alt lines vs main lines)
  - early vs late quote timing (fine quote-minute buckets and aggregates x side/series)
  - liquidity proxies: quote width x series x side, game leg count, player alt-line count,
    single-alt-line players (U3: f_line_vs_modal depth, f_alt_line, line depth)
  - wide-spread / total game context x market x side (U2 schedule join; U3 features)
  - red-team refinements of prior U2 candidates (RECYDS YES, PASSYDS YES, quote_at_30m)
Multiple testing: BH q=0.10 over all evaluated variants + Bonferroni 0.05/M.
Cluster bootstrap by game and by date (B=2000, conservative p = max(p_game, p_date)).
Frozen U1 discovery candidates are scored ONCE on the holdout at the end.
"""
import json
import os
import re
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
OUT = os.path.join(ROOT, "research", "freebuff_runs", "gb200_030_work", "out")
os.makedirs(OUT, exist_ok=True)

B = 2000
BH_Q = 0.10
SEED = 20261230
HOLDOUT_START = "2026-12-28"

# ----------------------------------------------------------------------------- helpers
ALIASES = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
    "JAX": "JAX", "KC": "KC", "LAC": "LAC", "LAR": "LA", "LA": "LA",
    "LV": "LV", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SEA": "SEA",
    "SF": "SF", "TB": "TB", "TEN": "TEN", "WAS": "WAS", "WSH": "WAS",
}


def parse_game_teams(gfull):
    if not isinstance(gfull, str) or len(gfull) <= 7:
        return None, None
    s = gfull[7:]
    for i in range(1, len(s)):
        a, b = s[:i], s[i:]
        if a in ALIASES and b in ALIASES and ALIASES[a] != ALIASES[b]:
            return ALIASES[a], ALIASES[b]
    return None, None


def wilson_low(k, n, z=1.96):
    if n == 0:
        return np.nan
    p = k / n
    den = 1 + z * z / n
    cen = p + z * z / (2 * n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (cen - half) / den


def bh_qvalues(pvals):
    """Benjamini-Hochberg q-values; NaN p treated as 1."""
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    pp = np.where(np.isnan(p), 1.0, p)
    order = np.argsort(pp)
    ranked = pp[order]
    q = np.minimum.accumulate((ranked * m / np.arange(1, m + 1))[::-1])[::-1]
    q = np.minimum(q, 1.0)
    out[order] = q
    return out


def make_boot_indices(n_clusters, rng):
    """B x C matrix of cluster indices sampled with replacement."""
    return rng.integers(0, n_clusters, size=(B, n_clusters))


def boot_edge_stats(codes, n_clusters, sums_by_cluster, counts_by_cluster, idx,
                    boot_sums_cache, boot_counts_cache, sign):
    """Cluster-bootstrap one-sided p in the direction of sign (+1 keep / -1 avoid)."""
    if n_clusters == 0 or counts_by_cluster.sum() == 0:
        return np.nan
    key = id(idx)
    denom = boot_counts_cache[key]
    num = sums_by_cluster[idx].sum(axis=1)
    edges = num / denom
    if sign > 0:
        cnt = int((edges <= 0).sum())
    else:
        cnt = int((edges >= 0).sum())
    return (cnt + 1) / (B + 1)


def sign(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


# ----------------------------------------------------------------------------- load U1
def load_u1():
    cols = ["market_ticker", "side", "series", "sport", "mtype", "mtype2", "prot",
            "price", "model_p", "cal_p", "player", "game_key", "live", "lead_h",
            "n_tickets", "placed", "placed_date", "hit", "is_holdout"]
    df = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"),
                         columns=cols, filters=[("sport", "==", "nfl")])
    df = df.copy()
    df["line_tok"] = df["market_ticker"].str.split("-").str[-1]
    df["line_num"] = pd.to_numeric(df["line_tok"], errors="coerce")
    for mt in ["spread", "team_total"]:
        m = df["mtype"] == mt
        df.loc[m, "line_num"] = pd.to_numeric(
            df.loc[m, "line_tok"].str.extract(r"(\d+)")[0], errors="coerce")
    df = df[(df["price"] >= 0.80) & (df["price"] <= 0.95)].copy()
    return df


# ----------------------------------------------------------------------------- load U2
def load_u2():
    k = pd.read_csv(os.path.join(INP, "kalshi_legs_85_95.csv.gz"))
    kn = k[k["sport"].astype(str).str.upper() == "NFL"].copy()
    kn["series"] = kn["kalshi_ticker"].str.split("-").str[0]
    kn["line_tok"] = kn["kalshi_ticker"].str.split("-").str[-1]
    kn["line_num"] = pd.to_numeric(kn["line_tok"], errors="coerce")
    spr = kn["series"] == "KXNFLSPREAD"
    kn.loc[spr, "line_num"] = pd.to_numeric(
        kn.loc[spr, "line_tok"].str.extract(r"(\d+)")[0], errors="coerce")
    kn["width"] = (kn["ask"] - kn["bid"]).round(3)
    kn["game_legs"] = kn.groupby("game")["game"].transform("size")
    kn["player_lines"] = kn.groupby(["game", "player", "series"])["kalshi_ticker"].transform("nunique")
    # schedule join (read-only raw CSV, same approach as GB200-031)
    g = pd.read_csv(
        os.path.join(ROOT, "data", "raw", "nfl_games.csv"),
        usecols=["season", "game_type", "gameday", "away_team", "home_team",
                 "spread_line", "total_line"],
        low_memory=False,
    )
    g26 = g[(g["season"] == 2026) & (g["game_type"] == "REG")].copy()
    g26["gdate"] = pd.to_datetime(g26["gameday"])
    g26 = g26.rename(columns={"away_team": "away", "home_team": "home"})
    g26 = g26[["gdate", "away", "home", "spread_line", "total_line"]]
    kn["gfull"] = kn["game"].str.replace("NFL:", "", regex=False)
    teams = kn["gfull"].map(parse_game_teams)
    kn["away"] = [t[0] for t in teams]
    kn["home"] = [t[1] for t in teams]
    kn["gdate"] = pd.to_datetime(kn["gfull"].str[:7], format="%y%b%d")
    kn = kn.merge(g26, on=["gdate", "away", "home"], how="left")
    kn["abs_spread"] = kn["spread_line"].abs()
    return kn


# ----------------------------------------------------------------------------- load U3
def load_u3():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit",
            "f_abs_spread", "f_total", "f_wind", "f_temp", "f_snap", "f_route",
            "f_target_share", "f_wopr", "f_line_vs_modal", "f_alt_line"]
    df = pd.read_parquet(os.path.join(INP, "fs_parlay_legs.parquet"),
                         columns=cols, filters=[("sport", "==", "NFL")])
    df = df[(df["ask"] >= 0.80) & (df["ask"] <= 0.95)].copy()
    df["alt_depth"] = df["f_line_vs_modal"].abs()
    return df


# ----------------------------------------------------------------------------- variant masks
def u1_variants():
    V = []
    # --- line / alt-line depth x side (new dimension) ---
    ld = [
        ("prop_recyds", [(-1, 25, "line<=25"), (25, 60, "line25-60"), (60, 999, "line>=60")]),
        ("prop_rec", [(-1, 4, "line<=4"), (4, 99, "line>=5")]),
        ("prop_rshyds", [(-1, 40, "line<=40"), (40, 100, "line40-100"), (100, 999, "line>=100")]),
        ("prop_passyds", [(-1, 175, "line<=175"), (175, 300, "line176-300"), (300, 999, "line>=300")]),
        ("spread", [(-1, 7, "spread<=7"), (7, 999, "spread>=8")]),
        ("team_total", [(-1, 18, "tt<=18"), (18, 999, "tt>=19")]),
        ("total", [(-1, 45, "tot<=45"), (45, 999, "tot>=46")]),
    ]
    k = 0
    for mt, bins in ld:
        for lo, hi, lab in bins:
            for side in ["no", "yes"]:
                k += 1
                def make(mt=mt, lo=lo, hi=hi, side=side):
                    return lambda d: ((d["mtype"] == mt) & (d["line_num"] > lo) &
                                      (d["line_num"] <= hi) & (d["side"] == side))
                V.append(dict(id=f"U1-{k:02d}", universe="U1", relation="new",
                              rule=f"mtype={mt} & {lab} & side={side}", mask=make()))
    # --- line depth x price-band refinements (80-90 vs 90-95) ---
    extra = [
        ("prop_recyds & side=yes & line<=25 & price<0.90", lambda d: (d["mtype"] == "prop_recyds") & (d["side"] == "yes") & (d["line_num"] <= 25) & (d["price"] < 0.90)),
        ("prop_recyds & side=yes & line<=25 & price>=0.90", lambda d: (d["mtype"] == "prop_recyds") & (d["side"] == "yes") & (d["line_num"] <= 25) & (d["price"] >= 0.90)),
        ("prop_recyds & side=no & line>=60 & price>=0.90", lambda d: (d["mtype"] == "prop_recyds") & (d["side"] == "no") & (d["line_num"] >= 60) & (d["price"] >= 0.90)),
        ("prop_recyds & side=no & line>=60 & price<0.90", lambda d: (d["mtype"] == "prop_recyds") & (d["side"] == "no") & (d["line_num"] >= 60) & (d["price"] < 0.90)),
        ("prop_rec & side=yes & line<=4 & price>=0.90", lambda d: (d["mtype"] == "prop_rec") & (d["side"] == "yes") & (d["line_num"] <= 4) & (d["price"] >= 0.90)),
        ("prop_passyds & side=yes & line<=175 & price>=0.90", lambda d: (d["mtype"] == "prop_passyds") & (d["side"] == "yes") & (d["line_num"] <= 175) & (d["price"] >= 0.90)),
    ]
    for lab, fn in extra:
        k += 1
        V.append(dict(id=f"U1-{k:02d}", universe="U1", relation="new", rule=lab, mask=fn))
    return V


def u2_variants():
    V = []
    k = 0

    def add(rule, fn, relation="new"):
        nonlocal k
        k += 1
        V.append(dict(id=f"U2-{k:02d}", universe="U2", relation=relation,
                      rule=rule, mask=fn))

    # --- A. line depth x side (new granular line cells) ---
    bins = {
        "KXNFLRECYDS": [(-1, 25, "line<=25"), (25, 60, "line25-60"), (60, 999, "line>=60")],
        "KXNFLREC": [(-1, 4, "line<=4"), (4, 6, "line5-6"), (6, 99, "line>=7")],
        "KXNFLRSHYDS": [(-1, 35, "line<=35"), (35, 80, "line35-80"), (80, 999, "line>=80")],
        "KXNFLPASSYDS": [(-1, 200, "line<=200"), (200, 300, "line200-300"), (300, 999, "line>=300")],
    }
    for s, bs in bins.items():
        for lo, hi, lab in bs:
            for side in ["no", "yes"]:
                add(f"series={s} & {lab} & side={side}",
                    lambda d, s=s, lo=lo, hi=hi, side=side: (d["series"] == s) &
                    (d["line_num"] > lo) & (d["line_num"] <= hi) & (d["side"] == side))
    # spread threshold x side=no (yes side n=7 < 20)
    for lo, hi, lab in [(-1, 8, "spread<=8"), (8, 15, "spread9-15"), (15, 99, "spread>=15")]:
        add(f"series=KXNFLSPREAD & {lab} & side=no",
            lambda d, lo=lo, hi=hi: (d["series"] == "KXNFLSPREAD") &
            (d["line_num"] > lo) & (d["line_num"] <= hi) & (d["side"] == "no"))
    # total line x side (alt total depth)
    for lo, hi, lab, side in [(-1, 35, "line<=35", "yes"), (35, 58, "line35-58", "no"),
                              (35, 58, "line35-58", "yes"), (58, 999, "line>=58", "no")]:
        add(f"series=KXNFLTOTAL & {lab} & side={side}",
            lambda d, lo=lo, hi=hi, side=side: (d["series"] == "KXNFLTOTAL") &
            (d["line_num"] > lo) & (d["line_num"] <= hi) & (d["side"] == side))

    # --- B. liquidity proxies (quote width, alt-line menu, game coverage) ---
    for lab, fn in [
        ("player_lines=1 & side=no", lambda d: (d["player_lines"] == 1) & (d["side"] == "no")),
        ("player_lines=1 & side=yes", lambda d: (d["player_lines"] == 1) & (d["side"] == "yes")),
        ("player_lines>=3 & side=no", lambda d: (d["player_lines"] >= 3) & (d["side"] == "no")),
        ("player_lines>=3 & side=yes", lambda d: (d["player_lines"] >= 3) & (d["side"] == "yes")),
        ("player_lines=1 & series=KXNFLRECYDS & side=no", lambda d: (d["player_lines"] == 1) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("player_lines=1 & series=KXNFLREC & side=no", lambda d: (d["player_lines"] == 1) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("player_lines>=3 & series=KXNFLREC & side=yes", lambda d: (d["player_lines"] >= 3) & (d["series"] == "KXNFLREC") & (d["side"] == "yes")),
        ("player_lines>=3 & series=KXNFLREC & side=no", lambda d: (d["player_lines"] >= 3) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("game_legs<=15 & side=no", lambda d: (d["game_legs"] <= 15) & (d["side"] == "no")),
        ("game_legs<=15 & side=yes", lambda d: (d["game_legs"] <= 15) & (d["side"] == "yes")),
        ("game_legs>=80 & side=no", lambda d: (d["game_legs"] >= 80) & (d["side"] == "no")),
        ("game_legs>=80 & side=yes", lambda d: (d["game_legs"] >= 80) & (d["side"] == "yes")),
    ]:
        add(lab, fn)
    for s in ["KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS"]:
        for side in ["no", "yes"]:
            add(f"quote_width>=2c & series={s} & side={side}",
                lambda d, s=s, side=side: (d["width"] >= 0.02) & (d["series"] == s) & (d["side"] == side))
    for side in ["no", "yes"]:
        add(f"quote_width>=3c & side={side}",
            lambda d, side=side: (d["width"] >= 0.03) & (d["side"] == side))

    # --- C. early vs late lines (fine quote-minute cohorts + aggregates) ---
    for t in [5, 15, 20, 25, 30]:
        for side in ["no", "yes"]:
            add(f"quote_at_{t}m & side={side}",
                lambda d, t=t, side=side: (np.isclose(d["quote_minutes_before_start"].to_numpy(), t, atol=0.6)) &
                (d["side"].to_numpy() == side),
                relation=("redteam_refines:R1-U2-18/R1-U2-27..30" if side == "yes" else "new"))
    for lab, fn in [
        ("quote>=60m", lambda d: d["quote_minutes_before_start"] >= 60),
        ("quote>=60m & side=no", lambda d: (d["quote_minutes_before_start"] >= 60) & (d["side"] == "no")),
        ("quote>=180m", lambda d: d["quote_minutes_before_start"] >= 180),
        ("quote>=180m & side=no", lambda d: (d["quote_minutes_before_start"] >= 180) & (d["side"] == "no")),
        ("quote<=10m & series=KXNFLRECYDS & side=yes", lambda d: (d["quote_minutes_before_start"] <= 10) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "yes")),
        ("quote<=10m & series=KXNFLRECYDS & side=no", lambda d: (d["quote_minutes_before_start"] <= 10) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("quote<=10m & series=KXNFLREC & side=yes", lambda d: (d["quote_minutes_before_start"] <= 10) & (d["series"] == "KXNFLREC") & (d["side"] == "yes")),
        ("quote<=10m & series=KXNFLREC & side=no", lambda d: (d["quote_minutes_before_start"] <= 10) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("quote>=60m & series=KXNFLRECYDS & side=no", lambda d: (d["quote_minutes_before_start"] >= 60) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("quote>=60m & series=KXNFLREC & side=no", lambda d: (d["quote_minutes_before_start"] >= 60) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
    ]:
        add(lab, fn)

    # --- D. wide-spread / total game context x series x side (3-way, new) ---
    for lab, fn in [
        ("abs_spread>=7 & KXNFLRECYDS & side=no", lambda d: (d["abs_spread"] >= 7) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("abs_spread>=7 & KXNFLRECYDS & side=yes", lambda d: (d["abs_spread"] >= 7) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "yes")),
        ("abs_spread>=7 & KXNFLREC & side=no", lambda d: (d["abs_spread"] >= 7) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("abs_spread>=7 & KXNFLREC & side=yes", lambda d: (d["abs_spread"] >= 7) & (d["series"] == "KXNFLREC") & (d["side"] == "yes")),
        ("abs_spread>=10 & KXNFLREC & side=no", lambda d: (d["abs_spread"] >= 10) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("abs_spread>=10 & KXNFLRECYDS & side=no", lambda d: (d["abs_spread"] >= 10) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("abs_spread<=3 & KXNFLRECYDS & side=no", lambda d: (d["abs_spread"] <= 3) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("abs_spread<=3 & KXNFLREC & side=no", lambda d: (d["abs_spread"] <= 3) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("total>=47 & KXNFLRECYDS & side=no", lambda d: (d["total_line"] >= 47) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("total>=47 & KXNFLREC & side=no", lambda d: (d["total_line"] >= 47) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("total<=41 & KXNFLRECYDS & side=no", lambda d: (d["total_line"] <= 41) & (d["series"] == "KXNFLRECYDS") & (d["side"] == "no")),
        ("total<=41 & KXNFLREC & side=no", lambda d: (d["total_line"] <= 41) & (d["series"] == "KXNFLREC") & (d["side"] == "no")),
        ("abs_spread>=7 & KXNFLRSHYDS & side=no", lambda d: (d["abs_spread"] >= 7) & (d["series"] == "KXNFLRSHYDS") & (d["side"] == "no")),
        ("abs_spread>=10 & KXNFLRSHYDS & side=no", lambda d: (d["abs_spread"] >= 10) & (d["series"] == "KXNFLRSHYDS") & (d["side"] == "no")),
        ("total>=47 & KXNFLRSHYDS & side=no", lambda d: (d["total_line"] >= 47) & (d["series"] == "KXNFLRSHYDS") & (d["side"] == "no")),
    ]:
        add(lab, fn)

    # --- E. red-team refinements of prior U2 candidates ---
    for lab, fn in [
        ("series=KXNFLPASSYDS & side=yes & line<=200", lambda d: (d["series"] == "KXNFLPASSYDS") & (d["side"] == "yes") & (d["line_num"] <= 200)),
        ("series=KXNFLRECYDS & side=yes & line<=25", lambda d: (d["series"] == "KXNFLRECYDS") & (d["side"] == "yes") & (d["line_num"] <= 25)),
        ("series=KXNFLRECYDS & side=yes & line25-60", lambda d: (d["series"] == "KXNFLRECYDS") & (d["side"] == "yes") & (d["line_num"] > 25) & (d["line_num"] <= 60)),
        ("series=KXNFLREC & side=yes & line<=4", lambda d: (d["series"] == "KXNFLREC") & (d["side"] == "yes") & (d["line_num"] <= 4)),
    ]:
        add(lab, fn, relation="redteam_refines:prior_U2_candidate")

    # de-duplicate exact rules (defensive)
    seen = set()
    out = []
    for v in V:
        if v["rule"] in seen:
            continue
        seen.add(v["rule"])
        out.append(v)
    return out


def u3_variants():
    V = []
    k = 0

    def add(rule, fn):
        nonlocal k
        k += 1
        V.append(dict(id=f"U3-{k:02d}", universe="U3", relation="supporting_book_contract",
                      rule=rule, mask=fn))

    for rule, fn in [
        # alt-line depth / line vs modal
        ("alt_depth<=10 & player_receptions & YES", lambda d: (d["alt_depth"] <= 10) & (d["market"] == "player_receptions") & (d["side"] == "YES")),
        ("alt_depth<=10 & player_receptions & NO", lambda d: (d["alt_depth"] <= 10) & (d["market"] == "player_receptions") & (d["side"] == "NO")),
        ("alt_depth10-30 & player_reception_yds & YES", lambda d: (d["alt_depth"] > 10) & (d["alt_depth"] <= 30) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("alt_depth10-30 & player_reception_yds & NO", lambda d: (d["alt_depth"] > 10) & (d["alt_depth"] <= 30) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("alt_depth>25 & player_reception_yds & NO", lambda d: (d["alt_depth"] > 25) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("alt_depth<=10 & player_reception_yds & YES", lambda d: (d["alt_depth"] <= 10) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("alt_depth>30 & player_rush_yds & NO", lambda d: (d["alt_depth"] > 30) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("f_line_vs_modal==0 & NO", lambda d: (d["f_line_vs_modal"] == 0) & (d["side"] == "NO")),
        ("|f_line_vs_modal|<=2 & NO", lambda d: (d["alt_depth"] <= 2) & (d["side"] == "NO")),
        ("|f_line_vs_modal|11-25 & NO", lambda d: (d["alt_depth"] > 10) & (d["alt_depth"] <= 25) & (d["side"] == "NO")),
        ("|f_line_vs_modal|>25 & NO", lambda d: (d["alt_depth"] > 25) & (d["side"] == "NO")),
        # line depth x market x side
        ("line<=10 & player_rush_yds & NO", lambda d: (d["line"] <= 10) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("line10-35 & player_rush_yds & YES", lambda d: (d["line"] > 10) & (d["line"] <= 35) & (d["market"] == "player_rush_yds") & (d["side"] == "YES")),
        ("line>35 & player_rush_yds & YES", lambda d: (d["line"] > 35) & (d["market"] == "player_rush_yds") & (d["side"] == "YES")),
        ("line>35 & player_reception_yds & NO", lambda d: (d["line"] > 35) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("line>35 & player_reception_yds & YES", lambda d: (d["line"] > 35) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("line10-35 & player_reception_yds & NO", lambda d: (d["line"] > 10) & (d["line"] <= 35) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("line10-35 & player_reception_yds & YES", lambda d: (d["line"] > 10) & (d["line"] <= 35) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("line<=10 & player_receptions & YES", lambda d: (d["line"] <= 10) & (d["market"] == "player_receptions") & (d["side"] == "YES")),
        ("line<=10 & player_receptions & NO", lambda d: (d["line"] <= 10) & (d["market"] == "player_receptions") & (d["side"] == "NO")),
        # wide-spread / total game context x market x side
        ("abs_spread>=7 & player_reception_yds & YES", lambda d: (d["f_abs_spread"] >= 7) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("abs_spread>=7 & player_reception_yds & NO", lambda d: (d["f_abs_spread"] >= 7) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("abs_spread>=10 & player_reception_yds & NO", lambda d: (d["f_abs_spread"] >= 10) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("abs_spread>=7 & player_rush_yds & YES", lambda d: (d["f_abs_spread"] >= 7) & (d["market"] == "player_rush_yds") & (d["side"] == "YES")),
        ("abs_spread>=7 & player_rush_yds & NO", lambda d: (d["f_abs_spread"] >= 7) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("abs_spread>=10 & player_rush_yds & NO", lambda d: (d["f_abs_spread"] >= 10) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("abs_spread<=3 & player_reception_yds & NO", lambda d: (d["f_abs_spread"] <= 3) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("abs_spread<=3 & player_rush_yds & NO", lambda d: (d["f_abs_spread"] <= 3) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("total>=47 & player_reception_yds & YES", lambda d: (d["f_total"] >= 47) & (d["market"] == "player_reception_yds") & (d["side"] == "YES")),
        ("total>=47 & player_reception_yds & NO", lambda d: (d["f_total"] >= 47) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("total<=41 & player_reception_yds & NO", lambda d: (d["f_total"] <= 41) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("total<=41 & player_rush_yds & NO", lambda d: (d["f_total"] <= 41) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        ("total>=47 & player_rush_yds & NO", lambda d: (d["f_total"] >= 47) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
        # role / weather x market x side (new market-specific cells)
        ("wopr>=0.6 & player_receptions & YES", lambda d: (d["f_wopr"] >= 0.6) & (d["market"] == "player_receptions") & (d["side"] == "YES")),
        ("wopr>=0.6 & player_receptions & NO", lambda d: (d["f_wopr"] >= 0.6) & (d["market"] == "player_receptions") & (d["side"] == "NO")),
        ("route>=0.55 & player_receptions & YES", lambda d: (d["f_route"] >= 0.55) & (d["market"] == "player_receptions") & (d["side"] == "YES")),
        ("route>=0.55 & player_receptions & NO", lambda d: (d["f_route"] >= 0.55) & (d["market"] == "player_receptions") & (d["side"] == "NO")),
        ("target_share<0.08 & player_receptions & NO", lambda d: (d["f_target_share"] < 0.08) & (d["market"] == "player_receptions") & (d["side"] == "NO")),
        ("wind>=10 & player_reception_yds & NO", lambda d: (d["f_wind"] >= 10) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("temp<=50 & player_reception_yds & NO", lambda d: (d["f_temp"] <= 50) & (d["market"] == "player_reception_yds") & (d["side"] == "NO")),
        ("snap>=0.85 & player_rush_yds & NO", lambda d: (d["f_snap"] >= 0.85) & (d["market"] == "player_rush_yds") & (d["side"] == "NO")),
    ]:
        add(rule, fn)
    # de-duplicate
    seen = set()
    out = []
    for v in V:
        if v["rule"] in seen:
            continue
        seen.add(v["rule"])
        out.append(v)
    return out


# ----------------------------------------------------------------------------- fold assignment
def assign_folds(dates):
    """Chronological 3 folds by unique dates (1,2,3)."""
    ud = sorted(pd.Series(dates).dropna().unique())
    n = len(ud)
    if n == 0:
        return pd.Series([], dtype=int)
    c1 = max(1, n // 3)
    c2 = max(c1 + 1, (2 * n) // 3)
    mp = {}
    for i, d in enumerate(ud):
        mp[d] = 1 if i < c1 else (2 if i < c2 else 3)
    return pd.Series(dates).map(mp).astype(int)


# ----------------------------------------------------------------------------- evaluate one universe
def evaluate_universe(name, df, ref_col, cluster_game, cluster_date, date_col, variants, rng, hit_col="hit"):
    """df: discovery rows only. ref_col: 'price' or 'ask'."""
    n_rows = len(df)
    df = df.reset_index(drop=True)
    folds = assign_folds(df[date_col])
    # cluster codes
    game_codes, g_uniques = pd.factorize(df[cluster_game].astype(str))
    date_codes, d_uniques = pd.factorize(df[cluster_date].astype(str))
    ng, nd = len(g_uniques), len(d_uniques)
    idx_g = make_boot_indices(ng, rng)
    idx_d = make_boot_indices(nd, rng)
    cnt_g = np.bincount(game_codes, minlength=ng)
    cnt_d = np.bincount(date_codes, minlength=nd)
    boot_cnt_cache = {id(idx_g): cnt_g[idx_g].sum(axis=1),
                      id(idx_d): cnt_d[idx_d].sum(axis=1)}
    y = df[hit_col].to_numpy(dtype=float)
    ref = df[ref_col].to_numpy(dtype=float)
    diff = y - ref
    extra_ref = None
    if name == "U3":
        extra_ref = df["fair"].to_numpy(dtype=float)
    res = []
    for v in variants:
        mask = np.asarray(v["mask"](df), dtype=bool)
        if mask.dtype != bool:
            mask = mask.astype(bool)
        # mask functions built on DataFrame with index reset; ensure length
        if len(mask) != n_rows:
            raise RuntimeError(f"mask length mismatch {v['id']}: {len(mask)} vs {n_rows}")
        idx = np.where(mask)[0]
        n = len(idx)
        row = dict(variant_id=v["id"], universe=name, sport="NFL", rule=v["rule"],
                   relation=v["relation"], n=n)
        if n == 0:
            row.update(hits=0, hit=np.nan, ref_mean=np.nan, edge=np.nan,
                       edge_fair=np.nan, wilson_lo=np.nan, wilson_hi=np.nan,
                       dates=0, games=0, p_game=np.nan, p_date=np.nan, p_primary=np.nan,
                       folds_tested=0, folds_same_sign=0, fold_detail="")
            res.append(row)
            continue
        hits = float(y[idx].sum())
        hit = hits / n
        refm = float(ref[idx].mean())
        edge = hit - refm
        if extra_ref is not None:
            efair = hit - float(extra_ref[idx].mean())
        else:
            efair = np.nan
        # fold stats
        f = folds.iloc[idx].to_numpy()
        fold_parts = []
        ft = fs = 0
        sgn = sign(edge)
        for fi in [1, 2, 3]:
            fm = f == fi
            fn = int(fm.sum())
            if fn == 0:
                continue
            fe = float((diff[idx][fm]).mean())
            if fn >= 10:
                ft += 1
                if sign(fe) == sgn and sgn != 0:
                    fs += 1
            fold_parts.append(f"F{fi} n={fn} hit={y[idx][fm].mean():.3f} edge={fe*100:+.2f}")
        # cluster bootstrap
        s_g = np.bincount(game_codes[idx], weights=diff[idx], minlength=ng)
        s_d = np.bincount(date_codes[idx], weights=diff[idx], minlength=nd)
        p_g = boot_edge_stats(game_codes, ng, s_g, cnt_g, idx_g, None, boot_cnt_cache, sgn)
        p_d = boot_edge_stats(date_codes, nd, s_d, cnt_d, idx_d, None, boot_cnt_cache, sgn)
        p_primary = max(p_g, p_d)
        row.update(hits=hits, hit=hit, ref_mean=refm, edge=edge, edge_fair=efair,
                   wilson_lo=wilson_low(hits, n), wilson_hi=1.0,
                   dates=int(df.iloc[idx][date_col].nunique()),
                   games=int(df.iloc[idx][cluster_game].nunique()),
                   p_game=p_g, p_date=p_d, p_primary=p_primary,
                   folds_tested=ft, folds_same_sign=fs,
                   fold_detail="; ".join(fold_parts))
        res.append(row)
    return pd.DataFrame(res)


def score_holdout(df_hold, ref_col, variants):
    """Score frozen rules once on holdout rows."""
    out = []
    df = df_hold.reset_index(drop=True)
    y = df["hit"].to_numpy(dtype=float)
    ref = df[ref_col].to_numpy(dtype=float)
    for v in variants:
        mask = np.asarray(v["mask"](df), dtype=bool)
        n = int(mask.sum())
        if n == 0:
            out.append(dict(variant_id=v["id"], hold_n=0, hold_hit=np.nan,
                            hold_ref=np.nan, hold_edge=np.nan, hold_games=0,
                            hold_dates=0))
            continue
        hit = float(y[mask].mean())
        rm = float(ref[mask].mean())
        out.append(dict(variant_id=v["id"], hold_n=n, hold_hit=hit,
                        hold_ref=rm, hold_edge=hit - rm,
                        hold_games=int(df[mask]["game_key"].nunique()),
                        hold_dates=int(df[mask]["placed_date"].nunique())))
    return pd.DataFrame(out)


# ----------------------------------------------------------------------------- main
def main():
    rng = np.random.default_rng(SEED)

    # Load universes
    u1_all = load_u1()
    u2_all = load_u2()
    u3_all = load_u3()

    # ---- Holdout guard: no rows >= 2026-12-28 in U2/U3 discovery, and U1 split
    u2_dates_max = u2_all["date"].max()
    u3_dates_max = u3_all["date"].max()
    assert u2_dates_max < HOLDOUT_START, f"U2 has rows on/after holdout: {u2_dates_max}"
    assert u3_dates_max < HOLDOUT_START, f"U3 has rows on/after holdout: {u3_dates_max}"

    u1_disc = u1_all[u1_all["is_holdout"] == 0].copy()
    u1_hold = u1_all[u1_all["is_holdout"] == 1].copy()
    u2_disc = u2_all.copy()
    u3_disc = u3_all.copy()

    # Discovery variant lists; drop duplicate masks within each universe (keep first)
    def dedupe_masks(variants, df):
        seen = {}
        kept, dropped = [], []
        for v in variants:
            m = np.asarray(v["mask"](df.reset_index(drop=True)), dtype=bool)
            if int(m.sum()) == 0:
                # keep empty cells as logged zero-row tests; never dedupe them
                kept.append(v)
                continue
            key = np.packbits(m).tobytes()
            if key in seen:
                dropped.append((v["id"], v["rule"], seen[key]))
                continue
            seen[key] = v["id"]
            kept.append(v)
        return kept, dropped

    v1, d1 = dedupe_masks(u1_variants(), u1_disc)
    v2, d2 = dedupe_masks(u2_variants(), u2_disc)
    v3, d3 = dedupe_masks(u3_variants(), u3_disc)
    dropped_dupes = d1 + d2 + d3

    # Evaluate discovery only
    r1 = evaluate_universe("U1", u1_disc, "price", "game_key", "placed_date", "placed_date", v1, rng)
    r2 = evaluate_universe("U2", u2_disc, "ask", "game", "date", "date", v2, rng, hit_col="outcome_hit")
    r3 = evaluate_universe("U3", u3_disc, "ask", "gid", "date", "date", v3, rng)

    ledger = pd.concat([r1, r2, r3], ignore_index=True)

    # Multiple testing: BH over all evaluated variants (n>0) + Bonferroni
    evaluated = ledger["n"] > 0
    p = ledger["p_primary"].where(evaluated, np.nan)
    ledger["bh_q"] = np.nan
    ledger.loc[evaluated, "bh_q"] = bh_qvalues(p[evaluated].to_numpy())
    M = int(evaluated.sum())
    ledger["bonf_alpha"] = 0.05 / max(M, 1)
    ledger["bonf_pass"] = ledger["bh_q"] * 0 + (ledger["p_primary"] <= ledger["bonf_alpha"])
    ledger["bh_pass"] = ledger["bh_q"] <= BH_Q
    ledger["direction"] = np.where(ledger["edge"] > 0, "KEEP",
                                   np.where(ledger["edge"] < 0, "AVOID", "FLAT"))
    # per-universe BH too (reported)
    ledger["bh_q_univ"] = np.nan
    for uname in ["U1", "U2", "U3"]:
        m = (ledger["universe"] == uname) & (ledger["n"] > 0)
        if m.sum() > 0:
            ledger.loc[m, "bh_q_univ"] = bh_qvalues(ledger.loc[m, "p_primary"].to_numpy())
    # Qualification: n>=20, BH q<=0.10, >=2 folds same sign (and folds_tested>=2)
    ledger["disc_qualified"] = (
        (ledger["n"] >= 20) & ledger["bh_pass"] &
        (ledger["folds_tested"] >= 2) & (ledger["folds_same_sign"] >= 2)
    )
    ledger["frozen_candidate"] = (ledger["universe"] == "U1") & ledger["disc_qualified"]

    # ---- Freeze U1 qualified rules and score ONCE on holdout ---------------
    frozen_ids = ledger.loc[ledger["frozen_candidate"], "variant_id"].tolist()
    frozen_variants = [v for v in v1 if v["id"] in frozen_ids]
    hold_df = score_holdout(u1_hold, "price", frozen_variants) if frozen_variants else pd.DataFrame(
        columns=["variant_id", "hold_n", "hold_hit", "hold_ref", "hold_edge", "hold_games", "hold_dates"])
    ledger = ledger.merge(hold_df, on="variant_id", how="left")
    for c in ["hold_n", "hold_hit", "hold_ref", "hold_edge", "hold_games", "hold_dates"]:
        ledger[c] = ledger[c].where(ledger["frozen_candidate"], np.nan)

    # Verdicts
    verdicts = []
    for _, r in ledger.iterrows():
        if not bool(r["disc_qualified"]):
            v = "NOT CONFIRMED"
        elif r["universe"] in ("U2", "U3"):
            v = "INCONCLUSIVE"  # no holdout rows by construction
        else:  # U1 frozen candidate
            hn = r.get("hold_n", np.nan)
            if pd.isna(hn) or hn < 10:
                v = "INCONCLUSIVE"
            else:
                same = sign(r["hold_edge"]) == sign(r["edge"])
                if same:
                    v = "CONFIRMED"
                else:
                    v = "NOT CONFIRMED"
        verdicts.append(v)
    ledger["verdict"] = verdicts

    # diagnostics
    diag = dict(
        seed=SEED, B=B, bh_q=BH_Q, holdout_start=HOLDOUT_START,
        universes=dict(
            U1=dict(rows_band=int(len(u1_all)), disc_n=int(len(u1_disc)),
                    disc_dates=int(u1_disc["placed_date"].nunique()),
                    disc_games=int(u1_disc["game_key"].nunique()),
                    hold_n=int(len(u1_hold)),
                    hold_dates=int(u1_hold["placed_date"].nunique()),
                    hold_games=int(u1_hold["game_key"].nunique()),
                    disc_hit=float(u1_disc["hit"].mean()),
                    disc_price=float(u1_disc["price"].mean()),
                    hold_hit=float(u1_hold["hit"].mean()) if len(u1_hold) else None,
                    hold_price=float(u1_hold["price"].mean()) if len(u1_hold) else None),
            U2=dict(rows=int(len(u2_disc)), dates=int(u2_disc["date"].nunique()),
                    games=int(u2_disc["game"].nunique()),
                    hit=float(u2_disc["outcome_hit"].mean()),
                    ask=float(u2_disc["ask"].mean()),
                    schedule_join_missing=int(u2_disc["spread_line"].isna().sum()),
                    date_max=str(u2_dates_max)),
            U3=dict(rows=int(len(u3_disc)), dates=int(u3_disc["date"].nunique()),
                    games=int(u3_disc["gid"].nunique()),
                    hit=float(u3_disc["hit"].mean()),
                    ask=float(u3_disc["ask"].mean()),
                    fair=float(u3_disc["fair"].mean()),
                    date_max=str(u3_dates_max),
                    price_source="book_contract (NOT real Kalshi ask; supporting only)"),
        ),
        variants=dict(
            total_logged=int(len(ledger)), evaluated=M,
            by_universe=ledger.groupby("universe").size().to_dict(),
            qualified_by_universe={u: int(ledger[(ledger["universe"] == u) & ledger["disc_qualified"]].shape[0]) for u in ["U1", "U2", "U3"]},
            bh_pass_total=int(ledger["bh_pass"].sum()),
            bh_pass_by_universe=ledger[ledger["bh_pass"]].groupby("universe").size().to_dict(),
            bonf_pass_total=int(ledger["bonf_pass"].sum()),
            frozen_u1=int(len(frozen_ids)),
            verdicts=ledger["verdict"].value_counts().to_dict(),
            duplicate_masks_dropped=[list(x) for x in dropped_dupes],
        ),
    )

    ledger.to_csv(os.path.join(OUT, "gb200_030_variant_ledger.csv"), index=False)
    frozen = dict(study="GB200-030", lane="F_submarkets", sport="NFL",
                  holdout_start=HOLDOUT_START, bh_q=BH_Q,
                  frozen_rules=[v["rule"] for v in frozen_variants],
                  frozen_ids=frozen_ids)
    with open(os.path.join(OUT, "gb200_030_frozen_rules.json"), "w") as f:
        json.dump(frozen, f, indent=1)
    with open(os.path.join(OUT, "gb200_030_summary.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    # concise console summary
    print(json.dumps(diag, indent=1, default=str))
    print("\nTOP QUALIFIED (all universes, by p_primary):")
    q = ledger[ledger["disc_qualified"]].sort_values("p_primary")
    cols = ["variant_id", "universe", "rule", "n", "hit", "ref_mean", "edge",
            "folds_same_sign", "folds_tested", "bh_q", "verdict"]
    if len(q):
        print(q[cols].to_string(index=False))
    print("\nTOP 20 ALL VARIANTS (by p_primary, n>=20):")
    t = ledger[ledger["n"] >= 20].sort_values("p_primary").head(20)
    print(t[cols].to_string(index=False))


if __name__ == "__main__":
    main()
