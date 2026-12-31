#!/usr/bin/env python3
"""GB200-027-R2 C_frontier (NFL only): legs-vs-payout frontier, refill pass 2.

Research only. Reads derived research extracts read-only. No DB writes, no bets,
no orders, no git operations.

Two phases:
  discovery : reads only is_holdout == 0 rows (and U2, which has no holdout rows).
              Builds new empirical ticket frontier + filtered frontier + new
              per-leg variants (mask-hash deduped against prior lanes) and
              red-team diagnostics. Writes frozen_candidates.json.
  holdout   : reads only is_holdout == 1 rows, scores the frozen rules ONCE.

New relative to GB200-027-R1 (independence P_zero = p^K frontier):
  * Empirical ticket-level frontier: per slate date, one eligible leg per game
    (highest price), then up to 300 random K-leg subsets (all subsets if fewer
    than 300) -> empirical P(zero misses), median gross payout, implied prob.
  * Filtered empirical frontiers (new ticket shapes under stable leg filters).
  * New per-leg rules (U1/U2) in the 80-95% band; exact mask duplicate checks
    against GB200-026-R1 (3,067 U1 masks; 1,347 U2 masks) and GB200-025 U2
    masks, plus exact rule-string checks against 025/027 ledgers.
  * Red-team diagnostics on prior candidates (R1-027 BH pass and 0.94 floor,
    025-R2 pregame NO, 025-R1/R2 U2 receiving/passing YES leads).

Payout is gross decimal multiple (stake included) at real Kalshi prices.
No fees, no synthetic asks, no maker claims, no ROI/EDGE label.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
INP = ROOT / "research/gb200_zero_miss/inputs"
WORK = ROOT / "research/freebuff_runs/gb200_027_r2_nfl_c_frontier_work"
WORK.mkdir(parents=True, exist_ok=True)
REFILL1_DIR = ROOT / "research/freebuff_runs/00_FBQ-GB200-026-R1_nfl_B_nearlocks_work"
PRIOR_025_DIRS = [
    ROOT / "research/freebuff_runs/00_FBQ-GB200-025_work",
    ROOT / "research/freebuff_runs/gb200_025_r1_work",
    ROOT / "research/freebuff_runs/gb200_025_r2_work",
]
PRIOR_027_LEDGER = ROOT / "research/freebuff_runs/gb200_027_nfl_c_frontier_work/gb200_027_variant_ledger.jsonl"
SHARED_LEDGER = ROOT / "research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl"

SEED = 20261230
B_BOOT = 2000
TICKET_CAP = 300
HOLDOUT_START = "2026-12-28"

U1_FOLDS = [
    ("2026-10-29", "2026-11-15"),
    ("2026-11-21", "2026-12-17"),
    ("2026-12-21", "2026-12-27"),
]
U2_FOLDS = [
    ("2026-09-27", "2026-10-25"),
    ("2026-10-26", "2026-11-22"),
    ("2026-11-23", "2026-12-26"),
]

rng = np.random.default_rng(SEED)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Loading / preparation
# ---------------------------------------------------------------------------
def load_raw_u1(phase: str) -> pd.DataFrame:
    """Phase-safe read: discovery never loads is_holdout==1 rows; holdout never loads is_holdout==0."""
    want = 0 if phase == "discovery" else 1
    df = pd.read_parquet(INP / "real_distinct_legs.parquet", filters=[("is_holdout", "==", want)])
    df = df[df["sport"].astype(str).str.lower() == "nfl"].copy()
    if phase == "discovery":
        assert (df["is_holdout"].astype(int) == 0).all()
        assert (pd.to_datetime(df["placed_date"]).dt.strftime("%Y-%m-%d") < HOLDOUT_START).all()
    else:
        assert (df["is_holdout"].astype(int) == 1).all()
        assert (pd.to_datetime(df["placed_date"]).dt.strftime("%Y-%m-%d") >= HOLDOUT_START).all()
    return df


def add_u1_fields(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["date"] = pd.to_datetime(d["placed_date"]).dt.strftime("%Y-%m-%d")
    d["hit"] = d["hit"].astype(int)
    d["price"] = d["price"].astype(float)
    d["game_key"] = d["game_key"].astype(str)
    d["series"] = d["series"].astype(str)
    d["mtype"] = d["mtype"].astype(str)
    d["mtype2"] = d["mtype2"].astype(str)
    d["side"] = d["side"].astype(str).str.lower()
    d["prot_bool"] = d["prot"].astype(str).str.lower().eq("true")
    d["prot_false"] = d["prot"].astype(str).str.lower().eq("false")
    d["live_false_b"] = d["live"].notna() & d["live"].astype(str).str.lower().eq("false")
    d["live_missing_b"] = d["live"].isna()
    d["not_prop_recyds_no"] = ~((d["mtype"] == "prop_recyds") & (d["side"] == "no"))
    d["weekday"] = pd.to_datetime(d["date"]).dt.day_name().str[:3]
    if "ticket_n_legs" not in d.columns:
        d["ticket_n_legs"] = d.groupby("ticket")["ticket"].transform("size")
    if "game_n_legs" not in d.columns:
        d["game_n_legs"] = d.groupby("game_key")["game_key"].transform("size")
    if "slate_n_legs" not in d.columns:
        d["slate_n_legs"] = d.groupby("date")["date"].transform("size")
    return d


def prepare_u1_discovery(raw: pd.DataFrame) -> pd.DataFrame:
    atoms = _load_module(REFILL1_DIR / "refill1_atoms.py", "gb200_026_atoms")
    d = atoms.prepare_real(raw)
    d = add_u1_fields(d)
    return d


def prepare_u1_holdout(raw: pd.DataFrame) -> pd.DataFrame:
    # same derived fields, computed inside the holdout split (pregame-only)
    d = add_u1_fields(raw)
    return d


def prepare_u2() -> pd.DataFrame:
    k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
    d = k[k["sport"].astype(str).str.upper() == "NFL"].copy().reset_index(drop=True)
    assert (d["date"].astype(str) < HOLDOUT_START).all(), "U2 unexpectedly has holdout rows"
    d["date"] = d["date"].astype(str)
    d["hit"] = d["outcome_hit"].astype(int)
    d["price"] = d["ask"].astype(float)
    d["ask"] = d["ask"].astype(float)
    d["game_key"] = d["game"].astype(str) + "|" + d["date"]
    d["side"] = d["side"].astype(str).str.lower()
    d["series"] = d["kalshi_ticker"].astype(str).str.split("-").str[0]
    d["month"] = d["date"].str[5:7]
    d["weekday"] = pd.to_datetime(d["date"]).dt.day_name().str[:3]
    d["width"] = ((d["ask"] - d["bid"]) * 100.0).round(2)
    last_tok = d["kalshi_ticker"].astype(str).str.split("-").str[-1]
    d["num"] = pd.to_numeric(last_tok.str.extract(r"(\d+\.?\d*)")[0], errors="coerce")
    d["quote_time"] = d["quote_minutes_before_start"].astype(float)
    d["leg_type"] = d["leg_type"].astype(str)
    d["stat_family"] = d["stat_family"].astype(str)
    d["ticker"] = d["kalshi_ticker"].astype(str)
    return d


def add_ticker_u1(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["ticker"] = d["market_ticker"].astype(str)
    return d


# ---------------------------------------------------------------------------
# Stats helpers
# ---------------------------------------------------------------------------
def wilson(hits: int, n: int, z: float = 1.6448536):
    if n == 0:
        return (float("nan"), float("nan"))
    p = hits / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def boot_edge_from_clusters(hit, price, clusters, n_boot=B_BOOT):
    tmp = pd.DataFrame({"c": np.asarray(clusters), "h": np.asarray(hit, float), "p": np.asarray(price, float)})
    g = tmp.groupby("c", sort=False).agg(nn=("h", "size"), h=("h", "sum"), p=("p", "sum")).to_numpy(float)
    if len(g) < 2:
        return np.array([])
    idx = rng.integers(0, len(g), size=(n_boot, len(g)))
    bn = g[:, 0][idx].sum(axis=1)
    bh = g[:, 1][idx].sum(axis=1)
    bp = g[:, 2][idx].sum(axis=1)
    return bh / bn - bp / bn


def pvals_from_boot(eb):
    if len(eb) == 0:
        return float("nan"), float("nan")
    lo = (np.sum(eb <= 0) + 1) / (len(eb) + 1)
    hi = (np.sum(eb >= 0) + 1) / (len(eb) + 1)
    p_two = min(1.0, 2.0 * min(lo, hi))
    return float(lo), float(p_two)


def folds_for(df, array, date_col, folds):
    out = []
    dts = pd.to_datetime(df[date_col].astype(str)).to_numpy()
    mask = np.asarray(array, bool)
    for lo, hi in folds:
        m = mask & (dts >= np.datetime64(lo)) & (dts <= np.datetime64(hi))
        n = int(m.sum())
        if n == 0:
            out.append(dict(n=0, hits=0, hit=None, price=None, edge=None, games=0, dates=0))
        else:
            hit = float(df.loc[m, "hit"].mean())
            price = float(df.loc[m, "price"].mean())
            out.append(dict(
                n=n,
                hits=int(df.loc[m, "hit"].sum()),
                hit=hit,
                price=price,
                edge=hit - price,
                games=int(df.loc[m, "game_key"].nunique()),
                dates=int(df.loc[m, date_col].nunique()),
            ))
    tested = [r for r in out if r["n"] >= 10]
    overall_edge = float(df.loc[mask, "hit"].mean() - df.loc[mask, "price"].mean()) if mask.any() else 0.0
    if overall_edge >= 0:
        same = sum(1 for r in tested if r["edge"] is not None and r["edge"] > 0)
    else:
        same = sum(1 for r in tested if r["edge"] is not None and r["edge"] < 0)
    edges = [r["edge"] for r in out if r["n"] > 0 and r["edge"] is not None]
    return dict(
        folds_tested=len(tested),
        folds_same_sign=same,
        min_fold_edge=min(edges) if edges else None,
        max_fold_edge=max(edges) if edges else None,
        folds=out,
    )


def eval_per_leg(df, mask, name, universe, kind, date_col="date", cluster_col="game_key", folds=None):
    mask = np.asarray(mask, bool)
    z = df.loc[mask]
    n = int(len(z))
    hits = int(z["hit"].sum()) if n else 0
    hit = float(z["hit"].mean()) if n else None
    price = float(z["price"].mean()) if n else None
    edge = (hit - price) if n else None
    wlo, whi = wilson(hits, n) if n else (None, None)
    if n and z[cluster_col].nunique() >= 2:
        ebg = boot_edge_from_clusters(z["hit"], z["price"], z[cluster_col])
        p_one, p_two = pvals_from_boot(ebg)
    else:
        p_one = p_two = float("nan")
    if n and z[date_col].nunique() >= 2:
        ebd = boot_edge_from_clusters(z["hit"], z["price"], z[date_col])
        _, p_two_date = pvals_from_boot(ebd)
    else:
        p_two_date = float("nan")
    fs = folds_for(df, mask, date_col, folds) if folds is not None else dict(
        folds_tested=0, folds_same_sign=0, min_fold_edge=None, max_fold_edge=None, folds=[])
    rec = dict(
        kind=kind,
        universe=universe,
        sport="NFL",
        rule=name,
        n=n,
        hits=hits,
        hit=hit,
        price=price,
        edge=edge,
        wilson_lo=wlo,
        wilson_hi=whi,
        p_value=p_two,
        p_one_sided=p_one,
        p_edge_date=p_two_date,
        n_games=int(z[cluster_col].nunique()) if n else 0,
        n_dates=int(z[date_col].nunique()) if n else 0,
        folds_tested=fs["folds_tested"],
        folds_same_sign=fs["folds_same_sign"],
        min_fold_edge=fs["min_fold_edge"],
        max_fold_edge=fs["max_fold_edge"],
        folds=fs["folds"],
    )
    return rec


def bh_q(pvals):
    p = np.asarray(pvals, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return q
    vals = p[ok]
    order = np.argsort(vals)
    ranked = vals[order]
    qs = ranked * m / np.arange(1, m + 1)
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.minimum(qs, 1.0)
    qq = np.empty_like(vals)
    qq[order] = qs
    q[ok] = qq
    return q


# ---------------------------------------------------------------------------
# New per-leg rule builders
# ---------------------------------------------------------------------------
def build_u1_new_rules(d: pd.DataFrame):
    price = d["price"]
    band = (price >= 0.80) & (price <= 0.95)
    sn = d["side"] == "no"
    sy = d["side"] == "yes"
    pf = d["prot_false"]
    lf = d["live_false_b"]
    npr = d["not_prop_recyds_no"]
    mt = d["mtype"]
    ser = d["series"]
    wd = d["weekday"]
    p_recyds_no = (mt == "prop_recyds") & sn
    prot_series = ["KXNFLRECYDSPROT", "KXNFLRECPROT", "KXNFLPASSYDSPROT",
                   "KXNFLRSHYDSPROT", "KXNFLPASSTDSPROT"]
    game_lines = mt.isin(["spread", "total", "team_total", "moneyline"])
    rules = [
        ("band80_95", band),
        ("band80_95 & side=no", band & sn),
        ("band80_95 & side=yes", band & sy),
        ("band80_95 & prot=false", band & pf),
        ("band80_95 & live=false", band & lf),
        ("band80_95 & not_prop_recyds_no", band & npr),
        ("band80_95 & side=no & not_prop_recyds_no", band & sn & npr),
        ("band80_95 & side=no & live=false", band & sn & lf),
        ("band80_95 & side=no & prot=false", band & sn & pf),
        ("band80_95 & side=no & live=false & prot=false", band & sn & lf & pf),
        ("band80_95 & side=yes & not_prop_recyds_no", band & sy & npr),
        ("band80_95 & mtype=prop_recyds", band & (mt == "prop_recyds")),
        ("band80_95 & mtype=prop_recyds & side=no", band & (mt == "prop_recyds") & sn),
        ("band80_95 & mtype=prop_recyds & side=yes", band & (mt == "prop_recyds") & sy),
        ("band80_95 & mtype!=prop_recyds & side=no", band & (mt != "prop_recyds") & sn),
        ("band80_95 & mtype=prop_td", band & (mt == "prop_td")),
        ("band80_95 & mtype=prop_td & side=no", band & (mt == "prop_td") & sn),
        ("band80_95 & mtype=prop_rec", band & (mt == "prop_rec")),
        ("band80_95 & mtype=prop_rec & side=no", band & (mt == "prop_rec") & sn),
        ("band80_95 & mtype=prop_rshyds", band & (mt == "prop_rshyds")),
        ("band80_95 & mtype=prop_passyds", band & (mt == "prop_passyds")),
        ("band80_95 & mtype in game_lines", band & game_lines),
        ("band80_95 & side=no & n_tickets==1", band & sn & (d["n_tickets"] == 1)),
        ("band80_95 & side=no & n_tickets>=2", band & sn & (d["n_tickets"] >= 2)),
        ("band80_95 & side=no & n_tickets>=3", band & sn & (d["n_tickets"] >= 3)),
        ("band80_95 & side=no & ticket_n_legs>=5", band & sn & (d["ticket_n_legs"] >= 5)),
        ("band80_95 & side=no & game_n_legs>=10", band & sn & (d["game_n_legs"] >= 10)),
        ("band80_95 & side=no & slate_n_legs>=50", band & sn & (d["slate_n_legs"] >= 50)),
        ("band80_95 & side=no & weekday=Sun", band & sn & (wd == "Sun")),
        ("band80_95 & side=no & weekday=Mon", band & sn & (wd == "Mon")),
        ("band80_95 & side=no & weekday=Thu", band & sn & (wd == "Thu")),
        ("band80_95 & side=no & weekday=Sat", band & sn & (wd == "Sat")),
        ("band80_95 & side=no & weekday not Sun/Thu", band & sn & (~wd.isin(["Sun", "Thu"]))),
        ("price[0.90,0.95] & side=no & not_prop_recyds_no",
         (price >= 0.90) & (price <= 0.95) & sn & npr),
        ("price[0.90,0.95] & side=no & live=false",
         (price >= 0.90) & (price <= 0.95) & sn & lf),
        ("price[0.90,0.95] & side=no & prot=false",
         (price >= 0.90) & (price <= 0.95) & sn & pf),
        ("price[0.85,0.90) & side=no & not_prop_recyds_no",
         (price >= 0.85) & (price < 0.90) & sn & npr),
        ("price[0.85,0.90) & side=no & live=false",
         (price >= 0.85) & (price < 0.90) & sn & lf),
        ("price[0.80,0.85) & side=no & not_prop_recyds_no",
         (price >= 0.80) & (price < 0.85) & sn & npr),
        ("series=KXNFLRECYDSPROT", ser == "KXNFLRECYDSPROT"),
        ("series=KXNFLRECPROT", ser == "KXNFLRECPROT"),
        ("series=KXNFLPASSYDSPROT", ser == "KXNFLPASSYDSPROT"),
        ("series=KXNFLRSHYDSPROT", ser == "KXNFLRSHYDSPROT"),
        ("series=KXNFLPASSTDSPROT", ser == "KXNFLPASSTDSPROT"),
        ("series=KXNFLTEAMTOTAL", ser == "KXNFLTEAMTOTAL"),
        ("series=KXNFLTOTAL", ser == "KXNFLTOTAL"),
        ("series=KXNFLSPREAD", ser == "KXNFLSPREAD"),
        ("series=KXNFLTD", ser == "KXNFLTD"),
        ("mtype2=alt_spread", d["mtype2"] == "alt_spread"),
        ("band80_95 & mtype2=alt_spread", band & (d["mtype2"] == "alt_spread")),
        ("band80_95 & series=KXNFLTD & side=no", band & (ser == "KXNFLTD") & sn),
        ("band80_95 & series=KXNFLTD & side=yes", band & (ser == "KXNFLTD") & sy),
        ("band80_95 & series=KXNFLRECYDSPROT & side=no", band & (ser == "KXNFLRECYDSPROT") & sn),
        ("band80_95 & series=KXNFLRECYDSPROT & side=yes", band & (ser == "KXNFLRECYDSPROT") & sy),
        ("band80_95 & series=KXNFLRECPROT & side=no", band & (ser == "KXNFLRECPROT") & sn),
        ("band80_95 & series=KXNFLRECPROT & side=yes", band & (ser == "KXNFLRECPROT") & sy),
        ("band80_95 & series in PROT series & side=no", band & ser.isin(prot_series) & sn),
        ("band80_95 & series in PROT series & side=yes", band & ser.isin(prot_series) & sy),
        ("band80_95 & live=false & not_prop_recyds_no", band & lf & npr),
        ("band80_95 & prot=false & not_prop_recyds_no", band & pf & npr),
        ("band80_95 & side=no & not_prop_recyds_no & live=false", band & sn & npr & lf),
        ("price>=0.95 & not_prop_recyds_no & live=false", (price >= 0.95) & npr & lf),
        ("price>=0.95 & not_prop_recyds_no & prot=false", (price >= 0.95) & npr & pf),
        ("price>=0.94 & side=no & not_prop_recyds_no", (price >= 0.94) & sn & npr),
        ("price>=0.94 & side=no & live=false", (price >= 0.94) & sn & lf),
        ("price>=0.94 & side=no & prot=false", (price >= 0.94) & sn & pf),
        ("band80_95 & side=no & p_recyds_no", band & sn & p_recyds_no),
        ("band80_95 & side=no & mtype=prop_td & live=false",
         band & sn & (mt == "prop_td") & lf),
    ]
    return rules


def build_u2_new_rules(d: pd.DataFrame):
    ask = d["ask"]
    price = d["price"]
    side = d["side"]
    ser = d["series"]
    sf = d["stat_family"]
    lt = d["leg_type"]
    qm = d["quote_time"]
    w = d["width"]
    num = d["num"]
    q20 = qm >= 20
    l20 = qm < 20
    rules = [
        ("stat_family=Receiving & side=yes & quote_time>=20m", (sf == "Receiving") & (side == "yes") & q20),
        ("stat_family=Receiving & side=yes & quote_time<20m", (sf == "Receiving") & (side == "yes") & l20),
        ("stat_family=Passing & side=yes & quote_time>=20m", (sf == "Passing") & (side == "yes") & q20),
        ("stat_family=Rushing & side=yes & quote_time>=20m", (sf == "Rushing") & (side == "yes") & q20),
        ("stat_family=Receiving & side=no & quote_time>=20m", (sf == "Receiving") & (side == "no") & q20),
        ("series=KXNFLREC & side=yes & quote_time>=20m", (ser == "KXNFLREC") & (side == "yes") & q20),
        ("series=KXNFLREC & side=yes & quote_time<20m", (ser == "KXNFLREC") & (side == "yes") & l20),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & ask<=0.89",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (ask <= 0.89)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & ask>=0.90",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (ask >= 0.90)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & ask<=0.89",
         (ser == "KXNFLPASSYDS") & (side == "yes") & q20 & (ask <= 0.89)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & ask>=0.90",
         (ser == "KXNFLPASSYDS") & (side == "yes") & q20 & (ask >= 0.90)),
        ("side=yes & quote_time>=20m & ask<=0.89", (side == "yes") & q20 & (ask <= 0.89)),
        ("side=yes & quote_time>=20m & ask>=0.90", (side == "yes") & q20 & (ask >= 0.90)),
        ("side=yes & quote_time>=20m & width<=1c", (side == "yes") & q20 & (w <= 1.05)),
        ("side=yes & quote_time>=20m & width>=2c", (side == "yes") & q20 & (w >= 1.95)),
        ("series=KXNFLRECYDS & side=no & quote_time>=20m", (ser == "KXNFLRECYDS") & (side == "no") & q20),
        ("series=KXNFLREC & side=no & quote_time>=20m", (ser == "KXNFLREC") & (side == "no") & q20),
        ("series=KXNFLRSHYDS & side=no & quote_time>=20m", (ser == "KXNFLRSHYDS") & (side == "no") & q20),
        ("series=KXNFLPASSYDS & side=no & quote_time>=20m", (ser == "KXNFLPASSYDS") & (side == "no") & q20),
        ("series=KXNFLTOTAL & side=yes", (ser == "KXNFLTOTAL") & (side == "yes")),
        ("series=KXNFLTOTAL & side=no", (ser == "KXNFLTOTAL") & (side == "no")),
        ("series=KXNFLTOTAL & side=no & ask<=0.89",
         (ser == "KXNFLTOTAL") & (side == "no") & (ask <= 0.89)),
        ("series=KXNFLTOTAL & side=no & ask>=0.90",
         (ser == "KXNFLTOTAL") & (side == "no") & (ask >= 0.90)),
        ("series=KXNFLSPREAD & side=yes", (ser == "KXNFLSPREAD") & (side == "yes")),
        ("series=KXNFLSPREAD & side=no & ask<=0.89",
         (ser == "KXNFLSPREAD") & (side == "no") & (ask <= 0.89)),
        ("series=KXNFLSPREAD & side=no & ask>=0.90",
         (ser == "KXNFLSPREAD") & (side == "no") & (ask >= 0.90)),
        ("series=KXNFLREC & side=yes & ask<=0.89", (ser == "KXNFLREC") & (side == "yes") & (ask <= 0.89)),
        ("series=KXNFLREC & side=yes & ask>=0.90", (ser == "KXNFLREC") & (side == "yes") & (ask >= 0.90)),
        ("series=KXNFLREC & side=yes & width<=1c", (ser == "KXNFLREC") & (side == "yes") & (w <= 1.05)),
        ("series=KXNFLREC & side=no & width<=1c", (ser == "KXNFLREC") & (side == "no") & (w <= 1.05)),
        ("series=KXNFLPASSYDS & side=yes & ask<=0.89",
         (ser == "KXNFLPASSYDS") & (side == "yes") & (ask <= 0.89)),
        ("series=KXNFLPASSYDS & side=yes & quote_time<20m",
         (ser == "KXNFLPASSYDS") & (side == "yes") & l20),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & line 35-60",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (num > 30) & (num <= 60)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & line<=30",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (num <= 30)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & line>=70",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (num >= 70)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & line<=225",
         (ser == "KXNFLPASSYDS") & (side == "yes") & q20 & (num <= 225)),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & line>=250",
         (ser == "KXNFLPASSYDS") & (side == "yes") & q20 & (num >= 250)),
        ("quote_time>=20m & side=no & ask<=0.89", q20 & (side == "no") & (ask <= 0.89)),
        ("quote_time>=20m & side=no & ask>=0.91", q20 & (side == "no") & (ask >= 0.91)),
        ("quote_time>=20m & side=no & width<=1c", q20 & (side == "no") & (w <= 1.05)),
        ("quote_time>=20m & side=no & width>=2c", q20 & (side == "no") & (w >= 1.95)),
        ("quote_time<=10m & side=yes", (qm <= 10) & (side == "yes")),
        ("quote_time<=10m & side=no", (qm <= 10) & (side == "no")),
        ("leg_type=player_yes & stat_family=Receiving & quote_time>=20m",
         (lt == "player_yes") & (sf == "Receiving") & q20),
        ("leg_type=player_yes & stat_family=Passing & quote_time>=20m",
         (lt == "player_yes") & (sf == "Passing") & q20),
        ("leg_type=player_no & stat_family=Receiving & quote_time>=20m",
         (lt == "player_no") & (sf == "Receiving") & q20),
        ("leg_type=player_no & stat_family=Rushing & quote_time>=20m",
         (lt == "player_no") & (sf == "Rushing") & q20),
        ("ask_band[0.85,0.88) & side=yes & quote_time>=20m",
         (ask >= 0.85) & (ask < 0.88) & (side == "yes") & q20),
        ("ask_band[0.88,0.91) & side=yes & quote_time>=20m",
         (ask >= 0.88) & (ask < 0.91) & (side == "yes") & q20),
        ("ask_band[0.85,0.88) & stat_family=Receiving & side=yes",
         (ask >= 0.85) & (ask < 0.88) & (sf == "Receiving") & (side == "yes")),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & ask>=0.91",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (ask >= 0.91)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & ask<=0.88",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (ask <= 0.88)),
        ("series=KXNFLRECYDS & side=yes & quote_time>=20m & month>=Nov",
         (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (d["month"] >= "11")),
        ("series=KXNFLPASSYDS & side=yes & quote_time>=20m & month>=Nov",
         (ser == "KXNFLPASSYDS") & (side == "yes") & q20 & (d["month"] >= "11")),
        ("stat_family=Spread & side=no", (sf == "Spread") & (side == "no")),
        ("stat_family=Total & side=no", (sf == "Total") & (side == "no")),
        ("stat_family=Total & side=yes", (sf == "Total") & (side == "yes")),
    ]
    return rules


# ---------------------------------------------------------------------------
# Prior mask hashes (dedupe against earlier lanes)
# ---------------------------------------------------------------------------
def prior_u1_hashes(d: pd.DataFrame, prior_rules_025_027: set):
    hashes = set()
    band_hashes = set()
    atoms = _load_module(REFILL1_DIR / "refill1_atoms.py", "gb200_026_atoms2")
    led = pd.read_csv(REFILL1_DIR / "refill1_real_ledger.csv", usecols=["rule"])
    rules = led["rule"].astype(str).tolist()
    for r in rules:
        try:
            m = atoms.mask_for(d, r).to_numpy(bool)
            hashes.add(hashlib.md5(m.tobytes()).hexdigest())
        except Exception:
            pass
    # prior GB200-025-R1/R2 U1 masks were evaluated on the price 0.80-0.95 subset.
    # Compare candidate masks that are wholly inside the band on the same band rows.
    band_mask = ((d["price"] >= 0.80) & (d["price"] <= 0.95)).to_numpy(bool)
    band_idx = d.index[band_mask]
    for modpath, modname in [
        (ROOT / "research/freebuff_runs/gb200_025_r1_work/gb200_025_r1_nfl_band_refill.py", "g025r1u1"),
        (ROOT / "research/freebuff_runs/gb200_025_r2_work/gb200_025_r2_nfl_band_refill.py", "g025r2u1"),
    ]:
        try:
            mod = _load_module(modpath, modname)
            n, conds = mod.build_u1()
            nd = n[n["_holdout"] == 0]
            for _, m in conds:
                mm = m.reindex(band_idx, fill_value=False).fillna(False).to_numpy(bool)
                band_hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
        except Exception as e:
            print("warn prior 025 U1 masks:", modname, e)
    # prior GB200-027-R1 red-team masks (full discovery rows)
    p = d["price"]
    npr = d["not_prop_recyds_no"]
    prot_f = d["prot_false"]
    live_f = d["live_false_b"]
    recyds_no = (d["mtype"] == "prop_recyds") & (d["side"] == "no")
    prior_027_masks = [
        (p >= 0.90) & (d["side"] == "no"),
        (p >= 0.94) & (d["side"] == "no"),
        (p >= 0.95) & (d["side"] == "no"),
        (p >= 0.94) & prot_f,
        (p >= 0.95) & prot_f,
        (p >= 0.88) & recyds_no,
        (p >= 0.90) & recyds_no,
        (p >= 0.95) & recyds_no,
        (p >= 0.90) & ~recyds_no,
        (p >= 0.95) & ~recyds_no,
        (p >= 0.94) & d["model_p"].notna(),
        (p >= 0.94) & live_f,
    ]
    for m in prior_027_masks:
        mm = np.asarray(m, bool)
        hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
    return hashes, band_hashes, set(rules) | prior_rules_025_027


def prior_u2_hashes(d: pd.DataFrame, prior_rules_025_027: set):
    hashes = set()
    # GB200-025-R1 and R2 U2 masks (import their builders; main is guarded)
    for modpath, modname in [
        (ROOT / "research/freebuff_runs/gb200_025_r1_work/gb200_025_r1_nfl_band_refill.py", "g025r1"),
        (ROOT / "research/freebuff_runs/gb200_025_r2_work/gb200_025_r2_nfl_band_refill.py", "g025r2"),
    ]:
        try:
            mod = _load_module(modpath, modname)
            k, conds = mod.build_u2()
            if len(k) == len(d):
                for _, m in conds:
                    mm = m.reindex(d.index).fillna(False).to_numpy(bool)
                    hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
        except Exception as e:
            print("warn prior 025 U2 masks:", modname, e)
    # GB200-026-R1 U2 masks (recreate atom dict from its scan script, parse ledger rules)
    katoms = {
        "ask_band[0.85,0.88)": lambda x: (x["ask"] >= 0.85) & (x["ask"] < 0.88),
        "ask_band[0.88,0.90)": lambda x: (x["ask"] >= 0.88) & (x["ask"] < 0.90),
        "ask_band[0.90,0.92)": lambda x: (x["ask"] >= 0.90) & (x["ask"] < 0.92),
        "ask_band[0.92,0.94)": lambda x: (x["ask"] >= 0.92) & (x["ask"] < 0.94),
        "ask_band[0.94,0.95]": lambda x: (x["ask"] >= 0.94) & (x["ask"] <= 0.95),
        "ask>=0.88": lambda x: x["ask"] >= 0.88,
        "ask>=0.90": lambda x: x["ask"] >= 0.90,
        "ask>=0.92": lambda x: x["ask"] >= 0.92,
        "ask>=0.94": lambda x: x["ask"] >= 0.94,
        "ask>=0.95": lambda x: x["ask"] >= 0.95,
        "ask==0.95": lambda x: x["ask"] == 0.95,
        "ask_band[0.85,0.86)": lambda x: (x["ask"] >= 0.85) & (x["ask"] < 0.86),
        "ask_band[0.86,0.87)": lambda x: (x["ask"] >= 0.86) & (x["ask"] < 0.87),
        "ask_band[0.90,0.91)": lambda x: (x["ask"] >= 0.90) & (x["ask"] < 0.91),
        "ask_band[0.91,0.92)": lambda x: (x["ask"] >= 0.91) & (x["ask"] < 0.92),
        "spread<=0.01": lambda x: x["_spread"] <= 0.01,
        "spread>=0.02": lambda x: x["_spread"] >= 0.02,
        "spread>=0.03": lambda x: x["_spread"] >= 0.03,
        "spread>=0.04": lambda x: x["_spread"] >= 0.04,
        "spread==0.01": lambda x: x["_spread"] == 0.01,
        "spread==0.02": lambda x: x["_spread"] == 0.02,
        "leg_type=player_no": lambda x: x["leg_type"] == "player_no",
        "leg_type=player_yes": lambda x: x["leg_type"] == "player_yes",
        "leg_type=game_team": lambda x: x["leg_type"] == "game_team",
        "leg_type=game_total": lambda x: x["leg_type"] == "game_total",
        "stat_family=Receiving": lambda x: x["stat_family"] == "Receiving",
        "stat_family=Rushing": lambda x: x["stat_family"] == "Rushing",
        "stat_family=Passing": lambda x: x["stat_family"] == "Passing",
        "stat_family=Spread": lambda x: x["stat_family"] == "Spread",
        "stat_family=Total": lambda x: x["stat_family"] == "Total",
        "stat_family=ML": lambda x: x["stat_family"] == "ML",
        "side=no": lambda x: x["side"] == "no",
        "side=yes": lambda x: x["side"] == "yes",
        "quote_min<=10": lambda x: x["quote_minutes_before_start"] <= 10,
        "quote_min<=30": lambda x: x["quote_minutes_before_start"] <= 30,
        "quote_min>60": lambda x: x["quote_minutes_before_start"] > 60,
        "qmin<=5": lambda x: x["quote_minutes_before_start"] <= 5,
        "qmin_5_10": lambda x: (x["quote_minutes_before_start"] > 5) & (x["quote_minutes_before_start"] <= 10),
        "qmin_10_20": lambda x: (x["quote_minutes_before_start"] > 10) & (x["quote_minutes_before_start"] <= 20),
        "qmin_20_30": lambda x: (x["quote_minutes_before_start"] > 20) & (x["quote_minutes_before_start"] <= 30),
        "qmin_30_60": lambda x: (x["quote_minutes_before_start"] > 30) & (x["quote_minutes_before_start"] <= 60),
        "qmin>120": lambda x: x["quote_minutes_before_start"] > 120,
        "date>=2026-12-01": lambda x: x["date"] >= "2026-12-01",
        "date>=2026-11-15": lambda x: x["date"] >= "2026-11-15",
        "date<=2026-10-31": lambda x: x["date"] <= "2026-10-31",
        "leg_type=game_team & side=no": lambda x: (x["leg_type"] == "game_team") & (x["side"] == "no"),
        "leg_type=game_team & side=yes": lambda x: (x["leg_type"] == "game_team") & (x["side"] == "yes"),
        "leg_type=player_yes & stat_family=Passing": lambda x: (x["leg_type"] == "player_yes") & (x["stat_family"] == "Passing"),
        "leg_type=player_yes & stat_family=Receiving": lambda x: (x["leg_type"] == "player_yes") & (x["stat_family"] == "Receiving"),
        "leg_type=player_no & stat_family=Rushing": lambda x: (x["leg_type"] == "player_no") & (x["stat_family"] == "Rushing"),
        "leg_type=player_no & stat_family=Receiving": lambda x: (x["leg_type"] == "player_no") & (x["stat_family"] == "Receiving"),
        "leg_type=player_no & stat_family=Passing": lambda x: (x["leg_type"] == "player_no") & (x["stat_family"] == "Passing"),
    }
    x = d.copy()
    x["_spread"] = (x["ask"] - x["bid"]).round(4)
    kcond = {n: fn(x).fillna(False) for n, fn in katoms.items()}
    led = pd.read_csv(REFILL1_DIR / "refill1_kalshi_ledger.csv", usecols=["rule"])
    rules = led["rule"].astype(str).tolist()
    for r in rules:
        parts = [p.strip() for p in r.split(" & ")]
        if all(p in kcond for p in parts):
            m = np.ones(len(x), bool)
            for p in parts:
                m &= kcond[p].to_numpy(bool)
            hashes.add(hashlib.md5(m.tobytes()).hexdigest())
    return hashes, set(rules) | prior_rules_025_027


# ---------------------------------------------------------------------------
# Empirical ticket frontier
# ---------------------------------------------------------------------------
def empirical_frontier(df, universe, pool_name, floors, ks, date_col, folds):
    rows = []
    for floor in floors:
        elig = df[(df["price"] >= floor) & df["price"].notna()].copy()
        if len(elig) == 0:
            for K in ks:
                rows.append(dict(
                    kind="ticket_frontier", universe=universe, sport="NFL",
                    pool=pool_name, rule=f"{pool_name}|floor>={floor:.2f}|K={K}",
                    floor=floor, K=K, n_tickets=0, n_dates=0, hits=0,
                    P_zero=None, implied_mean=None, median_payout=None,
                    mean_payout=None, gross_ev_multiple=None, edge=None,
                    p_value=None, p_one_sided=None, p_edge_date=None,
                    folds_tested=0, folds_same_sign=0, min_fold_edge=None,
                    max_fold_edge=None, evaluable=False))
            continue
        elig["_no"] = (elig["side"] == "no").astype(int)
        if "ticker" not in elig.columns:
            elig["ticker"] = elig["market_ticker"].astype(str)
        elig = elig.sort_values(["price", "_no", "ticker"], ascending=[False, False, True])
        ded = elig.drop_duplicates("game_key", keep="first")
        date_groups = []
        for dt, g in ded.groupby(date_col, sort=False):
            date_groups.append((str(dt), g["hit"].to_numpy(float), g["price"].to_numpy(float)))
        for K in ks:
            date_stats = []
            payout_arrays = []
            for dt, hits, prices in date_groups:
                G = len(hits)
                if G < K:
                    continue
                if math.comb(G, K) <= TICKET_CAP:
                    idx = np.array(list(itertools.combinations(range(G), K)), dtype=int)
                else:
                    scores = rng.random((TICKET_CAP, G))
                    idx = np.argpartition(-scores, K - 1, axis=1)[:, :K]
                th = hits[idx].min(axis=1)
                pr = prices[idx].prod(axis=1)
                po = 1.0 / pr
                n = len(th)
                date_stats.append((dt, n, float(th.sum()), float(pr.sum()), float((th * po).sum())))
                payout_arrays.append(po)
            total_n = sum(x[1] for x in date_stats)
            if total_n == 0:
                rows.append(dict(
                    kind="ticket_frontier", universe=universe, sport="NFL",
                    pool=pool_name, rule=f"{pool_name}|floor>={floor:.2f}|K={K}",
                    floor=floor, K=K, n_tickets=0, n_dates=0, hits=0,
                    P_zero=None, implied_mean=None, median_payout=None,
                    mean_payout=None, gross_ev_multiple=None, edge=None,
                    p_value=None, p_one_sided=None, p_edge_date=None,
                    folds_tested=0, folds_same_sign=0, min_fold_edge=None,
                    max_fold_edge=None, evaluable=False))
                continue
            total_h = sum(x[2] for x in date_stats)
            total_si = sum(x[3] for x in date_stats)
            total_sr = sum(x[4] for x in date_stats)
            all_payouts = np.concatenate(payout_arrays)
            p0 = total_h / total_n
            implied = total_si / total_n
            edge = p0 - implied
            med_payout = float(np.median(all_payouts))
            mean_payout = float(all_payouts.mean())
            gross_ev = total_sr / total_n - 1.0
            # date-cluster bootstrap p (two-sided and one-sided positive edge)
            ds = np.array([[x[1], x[2], x[3]] for x in date_stats], float)
            if len(ds) >= 2:
                idx = rng.integers(0, len(ds), size=(B_BOOT, len(ds)))
                bn = ds[:, 0][idx].sum(axis=1)
                bh = ds[:, 1][idx].sum(axis=1)
                bi = ds[:, 2][idx].sum(axis=1)
                eb = bh / bn - bi / bn
                p_one, p_two = pvals_from_boot(eb)
            else:
                p_one = p_two = float("nan")
            # fold edges from date_stats
            fold_edges = []
            folds_tested = 0
            folds_same = 0
            for lo, hi in folds:
                fn = 0
                fh = 0.0
                fi = 0.0
                for dt, n, h, si, _ in date_stats:
                    if lo <= dt <= hi:
                        fn += n
                        fh += h
                        fi += si
                if fn >= 10:
                    fe = fh / fn - fi / fn
                    fold_edges.append(fe)
                    folds_tested += 1
                    if (edge >= 0 and fe > 0) or (edge < 0 and fe < 0):
                        folds_same += 1
            rows.append(dict(
                kind="ticket_frontier", universe=universe, sport="NFL",
                pool=pool_name, rule=f"{pool_name}|floor>={floor:.2f}|K={K}",
                floor=floor, K=K, n_tickets=int(total_n), n_dates=len(date_stats),
                hits=int(total_h), P_zero=p0, implied_mean=implied,
                median_payout=med_payout, mean_payout=mean_payout,
                gross_ev_multiple=gross_ev, edge=edge,
                p_value=p_two, p_one_sided=p_one, p_edge_date=p_two,
                folds_tested=folds_tested, folds_same_sign=folds_same,
                min_fold_edge=min(fold_edges) if fold_edges else None,
                max_fold_edge=max(fold_edges) if fold_edges else None,
                evaluable=bool(total_n >= 30 and len(date_stats) >= 3),
            ))
    return rows


# ---------------------------------------------------------------------------
# Pooled empirical (hypergeometric without replacement) frontier
# ---------------------------------------------------------------------------
def pooled_frontier(df, universe, pool_name, floors, ks, date_col, folds):
    """K legs sampled without replacement from the eligible pool (all dates).

    P0 = C(H,K)/C(N,K) (exact empirical zero-miss probability for random K-subset).
    implied_mean = e_K(prices)/C(N,K) (exact mean product of prices over all K-subsets).
    median payout from 500 K-leg price draws (with replacement) from the pool.
    p-value = leg-level game-cluster bootstrap two-sided edge p for the pool at floor.
    """
    rows = []
    for floor in floors:
        elig = df[df["price"] >= floor].copy()
        N = len(elig)
        if N == 0:
            for K in ks:
                rows.append(dict(
                    kind="pooled_frontier", universe=universe, sport="NFL",
                    pool=pool_name, rule=f"pooled|{pool_name}|floor>={floor:.2f}|K={K}",
                    floor=floor, K=K, n_legs=0, n_tickets=0, n_dates=0, hits=0,
                    P_zero=None, implied_mean=None, median_payout=None,
                    mean_payout=None, gross_ev_multiple=None, edge=None,
                    p_value=None, p_one_sided=None, p_edge_date=None,
                    folds_tested=0, folds_same_sign=0, min_fold_edge=None,
                    max_fold_edge=None, evaluable=False))
            continue
        H = int(elig["hit"].sum())
        prices = elig["price"].to_numpy(float)
        maxK = int(max(ks))
        e = np.zeros(maxK + 1)
        e[0] = 1.0
        for p in prices:
            e[1:] = e[1:] + p * e[:-1]
        cluster_col = "game_key"
        if N and elig[cluster_col].nunique() >= 2:
            eb = boot_edge_from_clusters(elig["hit"], elig["price"], elig[cluster_col])
            p_one, p_two = pvals_from_boot(eb)
        else:
            p_one = p_two = float("nan")
        dts = elig[date_col].astype(str).to_numpy()
        # leg-level fold edges
        fold_edges = []
        for lo, hi in folds:
            fm = (dts >= lo) & (dts <= hi)
            if int(fm.sum()) >= 10:
                zf = elig.loc[fm]
                fold_edges.append(float(zf["hit"].mean() - zf["price"].mean()))
        for K in ks:
            if N < K:
                rows.append(dict(
                    kind="pooled_frontier", universe=universe, sport="NFL",
                    pool=pool_name, rule=f"pooled|{pool_name}|floor>={floor:.2f}|K={K}",
                    floor=floor, K=K, n_legs=N, n_tickets=0, n_dates=int(elig[date_col].nunique()),
                    hits=H, P_zero=None, implied_mean=None, median_payout=None,
                    mean_payout=None, gross_ev_multiple=None, edge=None,
                    p_value=None, p_one_sided=None, p_edge_date=None,
                    folds_tested=len(fold_edges), folds_same_sign=0,
                    min_fold_edge=min(fold_edges) if fold_edges else None,
                    max_fold_edge=max(fold_edges) if fold_edges else None,
                    evaluable=False))
                continue
            if H < K:
                p0 = 0.0
            else:
                p0 = 1.0
                for i in range(K):
                    p0 *= (H - i) / (N - i)
            implied = float(e[K] / math.comb(N, K))
            edge = p0 - implied
            # payout median from 500 K-leg price draws (with replacement)
            idx = rng.integers(0, N, size=(500, K))
            payouts = 1.0 / prices[idx].prod(axis=1)
            med_pay = float(np.median(payouts))
            mean_pay = float(payouts.mean())
            folds_same = sum(1 for fe in fold_edges if (edge >= 0 and fe > 0) or (edge < 0 and fe < 0))
            rows.append(dict(
                kind="pooled_frontier", universe=universe, sport="NFL",
                pool=pool_name, rule=f"pooled|{pool_name}|floor>={floor:.2f}|K={K}",
                floor=floor, K=K, n_legs=N, n_tickets=0,
                n_dates=int(elig[date_col].nunique()), hits=H,
                P_zero=float(p0), implied_mean=implied,
                median_payout=med_pay, mean_payout=mean_pay,
                gross_ev_multiple=None, edge=float(edge),
                p_value=p_two, p_one_sided=p_one, p_edge_date=p_two,
                folds_tested=len(fold_edges), folds_same_sign=folds_same,
                min_fold_edge=min(fold_edges) if fold_edges else None,
                max_fold_edge=max(fold_edges) if fold_edges else None,
                evaluable=bool(N >= 30 and elig[date_col].nunique() >= 3),
            ))
    return rows


def cluster_col_for(universe):
    return "game_key"


# ---------------------------------------------------------------------------
# Red-team diagnostics
# ---------------------------------------------------------------------------
def redteam_diag(df, mask, name, universe, date_col="date", cluster_col="game_key", extra_group_col=None):
    mask = np.asarray(mask, bool)
    sub = df.loc[mask].copy()
    n = len(sub)
    out = {"name": name, "universe": universe, "n": n}
    if n == 0:
        return out
    out.update(
        hits=int(sub["hit"].sum()),
        hit=float(sub["hit"].mean()),
        price=float(sub["price"].mean()),
        edge=float(sub["hit"].mean() - sub["price"].mean()),
        n_dates=int(sub[date_col].nunique()),
        n_games=int(sub[cluster_col].nunique()),
    )
    rec = eval_per_leg(df, mask, name, universe, "redteam_diag", date_col, cluster_col,
                       U1_FOLDS if universe == "U1" else U2_FOLDS)
    out.update(
        p_value=rec["p_value"],
        p_one_sided=rec["p_one_sided"],
        folds_tested=rec["folds_tested"],
        folds_same_sign=rec["folds_same_sign"],
        min_fold_edge=rec["min_fold_edge"],
        max_fold_edge=rec["max_fold_edge"],
    )
    vd = sub[date_col].value_counts()
    vg = sub[cluster_col].value_counts()
    out["top_date"] = str(vd.index[0])
    out["top_date_share"] = float(vd.iloc[0] / n)
    out["top_game"] = str(vg.index[0])
    out["top_game_share"] = float(vg.iloc[0] / n)
    # leave-one-date-out / leave-one-game-out edge ranges
    lodo = []
    for d in vd.index:
        s2 = sub[sub[date_col] != d]
        if len(s2):
            lodo.append(float(s2["hit"].mean() - s2["price"].mean()))
    logo = []
    for g in vg.index:
        s2 = sub[sub[cluster_col] != g]
        if len(s2):
            logo.append(float(s2["hit"].mean() - s2["price"].mean()))
    out["lodo_edge_min"] = min(lodo) if lodo else None
    out["lodo_edge_max"] = max(lodo) if lodo else None
    out["logo_edge_min"] = min(logo) if logo else None
    out["logo_edge_max"] = max(logo) if logo else None
    # drop top date / top game
    s_dt = sub[sub[date_col] != vd.index[0]]
    s_gm = sub[sub[cluster_col] != vg.index[0]]
    out["drop_top_date_n"] = int(len(s_dt))
    out["drop_top_date_edge"] = float(s_dt["hit"].mean() - s_dt["price"].mean()) if len(s_dt) else None
    out["drop_top_game_n"] = int(len(s_gm))
    out["drop_top_game_edge"] = float(s_gm["hit"].mean() - s_gm["price"].mean()) if len(s_gm) else None
    # leave-one-market-out
    if "mtype" in sub.columns:
        mcol = "mtype"
    elif "series" in sub.columns:
        mcol = "series"
    else:
        mcol = None
    if mcol is not None:
        vm = sub[mcol].value_counts()
        lomo = []
        for m in vm.index:
            if vm[m] < 5:
                continue
            s2 = sub[sub[mcol] != m]
            if len(s2):
                lomo.append(float(s2["hit"].mean() - s2["price"].mean()))
        out["lomo_edge_min"] = min(lomo) if lomo else None
        out["lomo_edge_max"] = max(lomo) if lomo else None
        out["top_market"] = str(vm.index[0])
        out["top_market_share"] = float(vm.iloc[0] / n)
    if extra_group_col and extra_group_col in sub.columns:
        ve = sub[extra_group_col].value_counts()
        leo = []
        for e in ve.index:
            if ve[e] < 5:
                continue
            s2 = sub[sub[extra_group_col] != e]
            if len(s2):
                leo.append(float(s2["hit"].mean() - s2["price"].mean()))
        out[f"drop_top_{extra_group_col}_edge"] = None
        s_top = sub[sub[extra_group_col] != ve.index[0]]
        if len(s_top):
            out[f"drop_top_{extra_group_col}_edge"] = float(s_top["hit"].mean() - s_top["price"].mean())
        out[f"loo_{extra_group_col}_edge_min"] = min(leo) if leo else None
        out[f"loo_{extra_group_col}_edge_max"] = max(leo) if leo else None
    # loss concentration
    misses = sub[sub["hit"] == 0]
    out["misses"] = int(len(misses))
    if len(misses):
        out["miss_date_counts"] = {str(k): int(v) for k, v in misses[date_col].value_counts().head(5).items()}
        if mcol is not None:
            out["miss_market_counts"] = {str(k): int(v) for k, v in misses[mcol].value_counts().head(5).items()}
    return out


# ---------------------------------------------------------------------------
# Discovery phase
# ---------------------------------------------------------------------------
def run_discovery():
    rng_local = np.random.default_rng(SEED)

    # Prior exact rule strings from 025 & 027 ledgers
    prior_rules = set()
    for p in PRIOR_025_DIRS:
        for fname in ["gb200_025_final_ledger.csv"]:
            fp = p / fname
            if fp.exists():
                x = pd.read_csv(fp)
                if "rule" in x.columns:
                    prior_rules |= set(x["rule"].astype(str))
        for fp in p.glob("out/*ledger*.csv"):
            try:
                x = pd.read_csv(fp, usecols=lambda c: c in ["rule", "universe"])
                if "rule" in x.columns:
                    if "universe" in x.columns:
                        prior_rules |= set(x[x["universe"] == "U1"]["rule"].astype(str))
                        prior_rules |= set(x[x["universe"] == "U2"]["rule"].astype(str))
                    else:
                        prior_rules |= set(x["rule"].astype(str))
            except Exception:
                pass
    if PRIOR_027_LEDGER.exists():
        x = pd.read_json(PRIOR_027_LEDGER, lines=True)
        prior_rules |= set(x["rule"].astype(str))

    raw_u1 = load_raw_u1("discovery")
    u1 = prepare_u1_discovery(raw_u1)
    u1 = add_ticker_u1(u1)
    u2 = prepare_u2()
    print(f"U1 discovery: {len(u1)} legs, {u1.date.nunique()} dates, {u1.game_key.nunique()} games")
    print(f"U2: {len(u2)} legs, {u2.date.nunique()} dates, {u2.game_key.nunique()} games")

    ledger_rows = []
    skipped_dupes = []

    # ---- 1) empirical ticket frontier (U1 + U2)
    u1_floors_full = [0.80, 0.82, 0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97]
    u1_floors_pool = [0.80, 0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95, 0.97]
    u1_ks = [1, 2, 3, 4, 5, 6, 8, 10, 12]
    u2_floors = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95]
    u2_ks = [1, 2, 3, 4, 5, 6, 8, 10, 12]

    band80_95 = (u1["price"] >= 0.80) & (u1["price"] <= 0.95)
    u1_pools = [
        ("unfiltered", np.ones(len(u1), bool), u1_floors_full),
        ("band80_95", band80_95.to_numpy(bool), u1_floors_pool),
        ("side_no", (u1["side"] == "no").to_numpy(bool), u1_floors_pool),
        ("prot_false", u1["prot_false"].to_numpy(bool), u1_floors_pool),
        ("live_false", u1["live_false_b"].to_numpy(bool), u1_floors_pool),
        ("not_prop_recyds_no", u1["not_prop_recyds_no"].to_numpy(bool), u1_floors_pool),
        ("band_side_no_not_recyds_no",
         (band80_95 & (u1["side"] == "no") & u1["not_prop_recyds_no"]).to_numpy(bool), u1_floors_pool),
    ]
    ticket_rows_u1 = []
    for pool_name, pmask, floors in u1_pools:
        sub = u1.loc[pmask]
        rows = empirical_frontier(sub, "U1", pool_name, floors, u1_ks, "date", U1_FOLDS)
        ticket_rows_u1.extend(rows)
    print("U1 ticket frontier cells:", len(ticket_rows_u1))

    u1_ks_pooled = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 17, 20]
    pooled_rows_u1 = []
    for pool_name, pmask, floors in u1_pools:
        sub = u1.loc[pmask]
        pooled_rows_u1.extend(pooled_frontier(sub, "U1", pool_name, floors, u1_ks_pooled, "date", U1_FOLDS))
    print("U1 pooled frontier cells:", len(pooled_rows_u1))

    u2_pools = [
        ("unfiltered", np.ones(len(u2), bool)),
        ("side_no", (u2["side"] == "no").to_numpy(bool)),
        ("player_no", (u2["leg_type"] == "player_no").to_numpy(bool)),
        ("series_recyds", (u2["series"] == "KXNFLRECYDS").to_numpy(bool)),
        ("series_passyds", (u2["series"] == "KXNFLPASSYDS").to_numpy(bool)),
        ("yes_quote20", ((u2["side"] == "yes") & (u2["quote_time"] >= 20)).to_numpy(bool)),
        ("yes_ask_le90", ((u2["side"] == "yes") & (u2["ask"] <= 0.90)).to_numpy(bool)),
        ("receiving_yes", ((u2["stat_family"] == "Receiving") & (u2["side"] == "yes")).to_numpy(bool)),
    ]
    pooled_rows_u2 = []
    u2_ks_pooled = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20]
    for pool_name, pmask in u2_pools:
        sub = u2.loc[pmask]
        pooled_rows_u2.extend(pooled_frontier(sub, "U2", pool_name, u2_floors, u2_ks_pooled, "date", U2_FOLDS))
    print("U2 pooled frontier cells:", len(pooled_rows_u2))
    ticket_rows_u2 = []
    for pool_name, pmask in u2_pools:
        sub = u2.loc[pmask]
        rows = empirical_frontier(sub, "U2", pool_name, u2_floors, u2_ks, "date", U2_FOLDS)
        ticket_rows_u2.extend(rows)
    print("U2 ticket frontier cells:", len(ticket_rows_u2))

    ledger_rows.extend(ticket_rows_u1)
    ledger_rows.extend(ticket_rows_u2)
    ledger_rows.extend(pooled_rows_u1)
    ledger_rows.extend(pooled_rows_u2)

    # ---- 2) new per-leg rules with exact dedupe
    u1_prior_hashes, u1_band_hashes, u1_prior_strings = prior_u1_hashes(u1, prior_rules)
    u2_prior_hashes, u2_prior_strings = prior_u2_hashes(u2, prior_rules)
    print("prior U1 mask hashes:", len(u1_prior_hashes), "band hashes:", len(u1_band_hashes),
          "prior U2 mask hashes:", len(u2_prior_hashes))

    new_seen_hashes = set()
    u1_band_mask = ((u1["price"] >= 0.80) & (u1["price"] <= 0.95)).to_numpy(bool)
    new_u1_rules = build_u1_new_rules(u1)
    kept_u1 = []
    for name, mask in new_u1_rules:
        m = np.asarray(mask, bool)
        h = hashlib.md5(m.tobytes()).hexdigest()
        inside_band = not bool(m[~u1_band_mask].any())
        h_band = hashlib.md5(m[u1_band_mask].tobytes()).hexdigest() if inside_band else None
        if (h in u1_prior_hashes or (h_band is not None and h_band in u1_band_hashes)
                or h in new_seen_hashes or name in u1_prior_strings):
            skipped_dupes.append(("U1", name))
            continue
        new_seen_hashes.add(h)
        kept_u1.append((name, m))
        rec = eval_per_leg(u1, m, name, "U1", "per_leg_rule", "date", "game_key", U1_FOLDS)
        rec["evaluable"] = bool(rec["n"] >= 10)
        ledger_rows.append(rec)
    print("U1 new per-leg rules kept:", len(kept_u1), "skipped dupes:", len([x for x in skipped_dupes if x[0] == "U1"]))

    new_u2_rules = build_u2_new_rules(u2)
    kept_u2 = []
    for name, mask in new_u2_rules:
        m = np.asarray(mask, bool)
        h = hashlib.md5(m.tobytes()).hexdigest()
        if h in u2_prior_hashes or h in new_seen_hashes or name in u2_prior_strings:
            skipped_dupes.append(("U2", name))
            continue
        new_seen_hashes.add(h)
        kept_u2.append((name, m))
        rec = eval_per_leg(u2, m, name, "U2", "per_leg_rule", "date", "game_key", U2_FOLDS)
        rec["evaluable"] = bool(rec["n"] >= 10)
        ledger_rows.append(rec)
    print("U2 new per-leg rules kept:", len(kept_u2), "skipped dupes:", len([x for x in skipped_dupes if x[0] == "U2"]))

    # ---- 3) multiplicity over evaluable new variants
    led = pd.DataFrame(ledger_rows)
    led["evaluable"] = led["evaluable"].fillna(False).astype(bool)
    pv = led["p_value"].to_numpy(float)
    # only evaluable variants enter the BH family
    pv_family = np.where(led["evaluable"].to_numpy(bool), pv, np.nan)
    q = bh_q(pv_family)
    led["q_bh"] = q
    m_eval = int(np.isfinite(pv_family).sum())
    led["bh_sig_q10"] = led["evaluable"] & np.isfinite(led["q_bh"]) & (led["q_bh"] <= 0.10)
    led["bonf_sig"] = led["evaluable"] & np.isfinite(led["p_value"]) & (led["p_value"] * max(m_eval, 1) <= 0.05)
    led["direction"] = np.where(led["edge"].fillna(0) >= 0, "KEEP", "AVOID")

    led.to_json(WORK / "r2_variant_ledger.jsonl", orient="records", lines=True)
    pd.DataFrame(skipped_dupes, columns=["universe", "rule"]).to_csv(WORK / "skipped_duplicates.csv", index=False)

    # compact frontier tables
    ticket_df = led[led["kind"] == "ticket_frontier"].copy()
    ticket_df.to_csv(WORK / "ticket_frontier_all.csv", index=False)
    ticket_df[ticket_df.universe == "U1"].to_csv(WORK / "ticket_frontier_u1.csv", index=False)
    ticket_df[ticket_df.universe == "U2"].to_csv(WORK / "ticket_frontier_u2.csv", index=False)
    pooled_df = led[led["kind"] == "pooled_frontier"].copy()
    pooled_df.to_csv(WORK / "pooled_frontier_all.csv", index=False)
    pooled_df[pooled_df.universe == "U1"].to_csv(WORK / "pooled_frontier_u1.csv", index=False)
    pooled_df[pooled_df.universe == "U2"].to_csv(WORK / "pooled_frontier_u2.csv", index=False)
    per_leg_df = led[led["kind"] == "per_leg_rule"].copy()
    per_leg_df.to_csv(WORK / "new_per_leg_rules.csv", index=False)

    # ---- 4) red-team diagnostics
    u1_rt_rules = [
        ("prior_r1_bh: price>=0.95 & not_prop_recyds_no",
         (u1["price"] >= 0.95) & u1["not_prop_recyds_no"]),
        ("prior_r1_floor094: price>=0.94", u1["price"] >= 0.94),
        ("prior_025r2: live=false & side=no & price>=0.90",
         u1["live_false_b"] & (u1["side"] == "no") & (u1["price"] >= 0.90)),
        ("prior_r1_floor095: price>=0.95", u1["price"] >= 0.95),
        ("ref: price>=0.94 & price<=0.95 & side=no",
         (u1["price"] >= 0.94) & (u1["price"] <= 0.95) & (u1["side"] == "no")),
        ("ref: price>=0.95 & side=no", (u1["price"] >= 0.95) & (u1["side"] == "no")),
        ("ref: price>=0.95 & prop_recyds_no",
         (u1["price"] >= 0.95) & (u1["mtype"] == "prop_recyds") & (u1["side"] == "no")),
    ]
    rt_rows = []
    for name, m in u1_rt_rules:
        rt_rows.append(redteam_diag(u1, m, name, "U1", "date", "game_key", "mtype"))
    u2_rt_rules = [
        ("prior_025r1_u2: series=KXNFLRECYDS & side=yes",
         (u2["series"] == "KXNFLRECYDS") & (u2["side"] == "yes")),
        ("prior_025r2_u2: KXNFLRECYDS & side=yes & quote_time>=20m",
         (u2["series"] == "KXNFLRECYDS") & (u2["side"] == "yes") & (u2["quote_time"] >= 20)),
        ("prior_025r2_u2: KXNFLPASSYDS & side=yes & quote_time>=20m",
         (u2["series"] == "KXNFLPASSYDS") & (u2["side"] == "yes") & (u2["quote_time"] >= 20)),
        ("prior_025r1_u2: stat_family=Passing & side=yes",
         (u2["stat_family"] == "Passing") & (u2["side"] == "yes")),
    ]
    for name, m in u2_rt_rules:
        rt_rows.append(redteam_diag(u2, m, name, "U2", "date", "game_key", "series"))
    # overlap / decomposition diagnostics for prior 025-R2 pregame NO and R1 BH pass
    a = u1["not_prop_recyds_no"] & (u1["price"] >= 0.95)
    b = u1["live_false_b"] & (u1["side"] == "no") & (u1["price"] >= 0.90)
    decomp = {
        "A_prior_r1_bh_n": int(a.sum()),
        "B_prior_025r2_n": int(b.sum()),
        "A_and_B_n": int((a & b).sum()),
        "A_and_not_B_n": int((a & ~b).sum()),
        "B_and_not_A_n": int((b & ~a).sum()),
    }
    for label, m in [("A_only", a & ~b), ("B_only", b & ~a), ("A_and_B", a & b)]:
        if int(m.sum()) > 0:
            z = u1[m]
            decomp[f"{label}_edge"] = float(z["hit"].mean() - z["price"].mean())
            decomp[f"{label}_hit"] = float(z["hit"].mean())
            decomp[f"{label}_price"] = float(z["price"].mean())

    rt_df = pd.DataFrame(rt_rows)
    rt_df.to_csv(WORK / "redteam_diag.csv", index=False)

    # ---- 5) freeze candidates from discovery only
    # U1 index-based lookup for masks by name
    u1_mask_map = {name: m for name, m in kept_u1}
    u2_mask_map = {name: m for name, m in kept_u2}

    # per-leg candidates (U1): BH pass + fold stable + n>=20
    qdf = per_leg_df[per_leg_df.evaluable].copy()
    qdf["folds_ok"] = qdf["folds_same_sign"] >= qdf["folds_tested"].clip(upper=2)  # at least 2 folds (or all if <2)
    # explicit: folds_tested>=2 and folds_same_sign>=2
    qdf["disc_qualified"] = (
        qdf["bh_sig_q10"] & (qdf["folds_tested"] >= 2) & (qdf["folds_same_sign"] >= 2) & (qdf["n"] >= 20)
    )
    u1_cands = qdf[(qdf.universe == "U1") & qdf.disc_qualified].copy()
    u1_cands = u1_cands.sort_values(["q_bh", "edge"], ascending=[True, False])
    if len(u1_cands) > 25:
        u1_cands = u1_cands.head(25)
    frozen_per_leg_u1 = u1_cands["rule"].tolist()
    # U2 candidates (no holdout rows): just report; freeze top for reference
    u2_cands = qdf[(qdf.universe == "U2") & qdf.disc_qualified].copy()
    u2_cands = u2_cands.sort_values(["q_bh", "edge"], ascending=[True, False])
    frozen_per_leg_u2 = u2_cands.head(25)["rule"].tolist()

    # ticket shapes: best P0 at meaningful payout targets (U1 discovery)
    t_u1 = ticket_df[(ticket_df.universe == "U1") & ticket_df.evaluable].copy()
    p_u1 = pooled_df[(pooled_df.universe == "U1") & pooled_df.evaluable].copy()
    frozen_shapes = []
    for src_kind, sdf in [("ticket_slate", t_u1), ("pooled_hyper", p_u1)]:
        for target in [1.5, 2.0, 3.0]:
            if src_kind == "ticket_slate":
                cand = sdf[(sdf.median_payout >= target) & (sdf.n_tickets >= 50) & (sdf.n_dates >= 5)]
            else:
                cand = sdf[(sdf.median_payout >= target) & (sdf.n_legs >= 30) & (sdf.n_dates >= 5)]
            if len(cand) == 0:
                continue
            best = cand.sort_values(["P_zero", "edge"], ascending=[False, False]).iloc[0]
            frozen_shapes.append(dict(
                kind=src_kind, target_payout=target, selection="max_P_zero",
                pool=best["pool"], floor=float(best["floor"]), K=int(best["K"]),
                disc_n_tickets=int(best["n_tickets"]) if pd.notna(best.get("n_tickets")) else 0,
                disc_n_legs=int(best["n_legs"]) if "n_legs" in best and pd.notna(best.get("n_legs")) else 0,
                disc_n_dates=int(best["n_dates"]),
                disc_P_zero=float(best["P_zero"]), disc_implied=float(best["implied_mean"]),
                disc_median_payout=float(best["median_payout"]), disc_edge=float(best["edge"]),
                disc_p=float(best["p_value"]) if pd.notna(best["p_value"]) else None,
                disc_q=float(best["q_bh"]) if pd.notna(best["q_bh"]) else None,
                disc_folds_tested=int(best["folds_tested"]),
                disc_folds_same_sign=int(best["folds_same_sign"]),
            ))
            cand_pos = cand[cand["edge"] > 0]
            if len(cand_pos):
                best2 = cand_pos.sort_values(["edge", "P_zero"], ascending=[False, False]).iloc[0]
                frozen_shapes.append(dict(
                    kind=src_kind, target_payout=target, selection="max_edge_positive",
                    pool=best2["pool"], floor=float(best2["floor"]), K=int(best2["K"]),
                    disc_n_tickets=int(best2["n_tickets"]) if pd.notna(best2.get("n_tickets")) else 0,
                    disc_n_legs=int(best2["n_legs"]) if "n_legs" in best2 and pd.notna(best2.get("n_legs")) else 0,
                    disc_n_dates=int(best2["n_dates"]),
                    disc_P_zero=float(best2["P_zero"]), disc_implied=float(best2["implied_mean"]),
                    disc_median_payout=float(best2["median_payout"]), disc_edge=float(best2["edge"]),
                    disc_p=float(best2["p_value"]) if pd.notna(best2["p_value"]) else None,
                    disc_q=float(best2["q_bh"]) if pd.notna(best2["q_bh"]) else None,
                    disc_folds_tested=int(best2["folds_tested"]),
                    disc_folds_same_sign=int(best2["folds_same_sign"]),
                ))

    frozen = {
        "lane": "GB200-027-R2 C_frontier NFL",
        "phase": "discovery",
        "frozen_per_leg_u1": frozen_per_leg_u1,
        "frozen_per_leg_u2": frozen_per_leg_u2,
        "prior_reference_u1": [
            "prior_r1_bh: price>=0.95 & not_prop_recyds_no",
            "prior_r1_floor094: price>=0.94",
            "prior_025r2: live=false & side=no & price>=0.90",
        ],
        "frozen_ticket_shapes": frozen_shapes,
        "redteam_decomp": decomp,
    }
    with open(WORK / "frozen_candidates.json", "w") as fh:
        json.dump(frozen, fh, indent=1, default=float)

    # summary JSON (discovery)
    summary = {
        "lane": "GB200-027-R2 C_frontier (NFL only)",
        "phase": "discovery",
        "seed": SEED,
        "ticket_cap_per_date": TICKET_CAP,
        "bootstrap_resamples": B_BOOT,
        "universes": {
            "U1_discovery": {
                "legs": int(len(u1)), "dates": int(u1.date.nunique()),
                "games": int(u1.game_key.nunique()),
                "date_min": str(u1.date.min()), "date_max": str(u1.date.max()),
                "hit": float(u1.hit.mean()), "price": float(u1.price.mean()),
            },
            "U2": {
                "legs": int(len(u2)), "dates": int(u2.date.nunique()),
                "games": int(u2.game_key.nunique()),
                "date_min": str(u2.date.min()), "date_max": str(u2.date.max()),
                "hit": float(u2.hit.mean()), "price": float(u2.price.mean()),
            },
        },
        "variants_defined": int(len(led)),
        "variants_evaluable": int(m_eval),
        "variant_breakdown": led["kind"].value_counts().to_dict(),
        "universe_breakdown": led["universe"].value_counts().to_dict(),
        "new_u1_rules_defined": len(new_u1_rules),
        "new_u1_rules_kept": len(kept_u1),
        "new_u2_rules_defined": len(new_u2_rules),
        "new_u2_rules_kept": len(kept_u2),
        "duplicates_skipped": len(skipped_dupes),
        "bh_pass_q10": int(led["bh_sig_q10"].sum()),
        "bonf_pass": int(led["bonf_sig"].sum()),
        "min_p_value": float(np.nanmin(led["p_value"].astype(float))) if np.isfinite(led["p_value"].astype(float)).any() else None,
        "bh_pass_by_kind": led[led["bh_sig_q10"]].groupby("kind").size().to_dict(),
        "bh_pass_by_universe": led[led["bh_sig_q10"]].groupby("universe").size().to_dict(),
        "frozen_per_leg_u1_count": len(frozen_per_leg_u1),
        "frozen_per_leg_u2_count": len(frozen_per_leg_u2),
        "frozen_shapes": frozen_shapes,
        "redteam_decomp": decomp,
    }
    with open(WORK / "summary_discovery.json", "w") as fh:
        json.dump(summary, fh, indent=1, default=float)

    # concise printouts
    print("variants defined/evaluable:", summary["variants_defined"], summary["variants_evaluable"])
    print("breakdown:", summary["variant_breakdown"], "universe:", summary["universe_breakdown"])
    print("BH pass:", summary["bh_pass_q10"], "Bonf:", summary["bonf_pass"], "BH by kind:", summary["bh_pass_by_kind"])
    print("frozen U1 per-leg:", len(frozen_per_leg_u1), "U2:", len(frozen_per_leg_u2), "shapes:", len(frozen_shapes))
    print("\nU1 pooled frontier best at >=2x (evaluable, top by P0):")
    xp = p_u1[(p_u1.median_payout >= 2.0) & (p_u1.n_legs >= 30) & (p_u1.n_dates >= 5)]
    if len(xp):
        print(xp.sort_values(["P_zero", "edge"], ascending=[False, False]).head(12)[
            ["pool", "floor", "K", "n_legs", "n_dates", "P_zero", "implied_mean",
             "median_payout", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"]
        ].to_string(index=False))
    print("\nU1 slate-level distinct-game frontier best at >=1.5x (evaluable, top by P0):")
    xt = t_u1[(t_u1.median_payout >= 1.5) & (t_u1.n_tickets >= 50) & (t_u1.n_dates >= 5)]
    if len(xt):
        print(xt.sort_values(["P_zero", "edge"], ascending=[False, False]).head(10)[
            ["pool", "floor", "K", "n_tickets", "n_dates", "P_zero", "implied_mean",
             "median_payout", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"]
        ].to_string(index=False))
    print("\nU1 new per-leg top by q (disc qualified):")
    cols = ["rule", "n", "hit", "price", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"]
    print(u1_cands[cols].head(20).to_string(index=False) if len(u1_cands) else "none")
    print("\nU2 new per-leg top by q (disc qualified):")
    print(u2_cands[cols].head(15).to_string(index=False) if len(u2_cands) else "none")
    print("\nRedteam decomp:", decomp)


# ---------------------------------------------------------------------------
# Holdout phase
# ---------------------------------------------------------------------------
def run_holdout():
    with open(WORK / "frozen_candidates.json") as fh:
        frozen = json.load(fh)
    raw_h = load_raw_u1("holdout")
    h = prepare_u1_holdout(raw_h)
    h = add_ticker_u1(h)
    print(f"U1 holdout: {len(h)} legs, {h.date.nunique()} dates, {h.game_key.nunique()} games")

    mask_map = {name: np.asarray(m, bool) for name, m in build_u1_new_rules(h)}
    prior_masks = {
        "prior_r1_bh: price>=0.95 & not_prop_recyds_no":
            np.asarray((h["price"] >= 0.95) & h["not_prop_recyds_no"], bool),
        "prior_r1_floor094: price>=0.94": np.asarray(h["price"] >= 0.94, bool),
        "prior_025r2: live=false & side=no & price>=0.90":
            np.asarray(h["live_false_b"] & (h["side"] == "no") & (h["price"] >= 0.90), bool),
    }
    all_masks = {**mask_map, **prior_masks}

    rows = []
    for name in frozen["frozen_per_leg_u1"] + frozen["prior_reference_u1"]:
        m = all_masks.get(name)
        if m is None:
            rows.append(dict(rule=name, error="mask_missing"))
            continue
        z = h.loc[m]
        n = int(len(z))
        hits = int(z["hit"].sum()) if n else 0
        hit = float(z["hit"].mean()) if n else None
        price = float(z["price"].mean()) if n else None
        edge = (hit - price) if n else None
        rows.append(dict(
            rule=name, holdout_n=n, holdout_hits=hits, holdout_hit=hit,
            holdout_price=price, holdout_edge=edge,
            holdout_games=int(z["game_key"].nunique()) if n else 0,
            holdout_dates=int(z["date"].nunique()) if n else 0,
        ))
    res = pd.DataFrame(rows)

    # merge discovery stats to assign verdict
    led = pd.read_json(WORK / "r2_variant_ledger.jsonl", lines=True)
    dec = led[led["kind"] == "per_leg_rule"].set_index("rule")
    out_rows = []
    for _, r in res.iterrows():
        name = r["rule"]
        if name in dec.index:
            d = dec.loc[name]
            disc = dict(disc_n=int(d["n"]), disc_hit=float(d["hit"]), disc_price=float(d["price"]),
                        disc_edge=float(d["edge"]), disc_p=float(d["p_value"]) if pd.notna(d["p_value"]) else None,
                        disc_q=float(d["q_bh"]) if pd.notna(d["q_bh"]) else None,
                        folds_tested=int(d["folds_tested"]), folds_same_sign=int(d["folds_same_sign"]))
            disc_qual = bool(d["bh_sig_q10"] and d["folds_tested"] >= 2 and d["folds_same_sign"] >= 2 and d["n"] >= 20)
            direction = str(d["direction"])
        elif name in frozen["prior_reference_u1"]:
            # compute discovery stats for prior reference rows from ledger? use redteam csv
            rt = pd.read_csv(WORK / "redteam_diag.csv")
            match = rt[rt["name"] == name]
            if len(match):
                m0 = match.iloc[0]
                disc = dict(disc_n=int(m0["n"]), disc_hit=float(m0["hit"]), disc_price=float(m0["price"]),
                            disc_edge=float(m0["edge"]), disc_p=float(m0["p_value"]) if pd.notna(m0["p_value"]) else None,
                            disc_q=None, folds_tested=int(m0["folds_tested"]),
                            folds_same_sign=int(m0["folds_same_sign"]))
            else:
                disc = dict(disc_n=0)
            disc_qual = False  # prior references are diagnostics, not new discovery-qualified
            direction = "KEEP"
        else:
            disc = {}
            disc_qual = False
            direction = "KEEP"
        hn = int(r["holdout_n"]) if pd.notna(r["holdout_n"]) else 0
        hg = int(r["holdout_games"]) if pd.notna(r["holdout_games"]) else 0
        hd = int(r["holdout_dates"]) if pd.notna(r["holdout_dates"]) else 0
        hedge = float(r["holdout_edge"]) if pd.notna(r["holdout_edge"]) else None
        if not disc_qual:
            verdict = "NOT CONFIRMED"
        elif hn >= 10 and hg >= 2 and hd >= 2 and hedge is not None:
            if direction == "KEEP":
                verdict = "CONFIRMED" if hedge > 0 else "NOT CONFIRMED"
            else:
                verdict = "CONFIRMED" if hedge < 0 else "NOT CONFIRMED"
        else:
            verdict = "INCONCLUSIVE"
        out_rows.append(dict(
            rule=name, direction=direction, **disc,
            disc_qualified=disc_qual,
            holdout_n=hn, holdout_hit=r["holdout_hit"], holdout_price=r["holdout_price"],
            holdout_edge=hedge, holdout_games=hg, holdout_dates=hd, verdict=verdict,
        ))
    out_df = pd.DataFrame(out_rows)
    out_df.to_csv(WORK / "frozen_per_leg_holdout.csv", index=False)

    # frozen ticket shapes scored once on holdout
    shape_rows = []
    for sh in frozen["frozen_ticket_shapes"]:
        pool = sh["pool"]
        # rebuild pool mask on holdout
        band = (h["price"] >= 0.80) & (h["price"] <= 0.95)
        pool_masks = {
            "unfiltered": np.ones(len(h), bool),
            "band80_95": np.asarray(band, bool),
            "side_no": np.asarray(h["side"] == "no", bool),
            "prot_false": np.asarray(h["prot_false"], bool),
            "live_false": np.asarray(h["live_false_b"], bool),
            "not_prop_recyds_no": np.asarray(h["not_prop_recyds_no"], bool),
            "band_side_no_not_recyds_no": np.asarray(band & (h["side"] == "no") & h["not_prop_recyds_no"], bool),
        }
        pm = pool_masks.get(pool, np.ones(len(h), bool))
        sub = h.loc[pm & (h["price"] >= sh["floor"])].copy()
        kind = sh.get("kind", "ticket_slate")
        shape_hold_n = 0
        shape_hit = None
        shape_price = None
        shape_payout = None
        shape_p0 = None
        shape_implied = None
        shape_med_pay = None
        if len(sub) and kind == "pooled_hyper":
            N = len(sub)
            H = int(sub["hit"].sum())
            K = int(sh["K"])
            if N >= K:
                p0 = 1.0 if H >= K else 0.0
                if H >= K:
                    for i in range(K):
                        p0 *= (H - i) / (N - i)
                e = np.zeros(K + 1)
                e[0] = 1.0
                for pr in sub["price"].to_numpy(float):
                    e[1:] = e[1:] + pr * e[:-1]
                shape_p0 = float(p0)
                shape_implied = float(e[K] / math.comb(N, K))
                idx = rng.integers(0, N, size=(300, K))
                shape_med_pay = float(np.median(1.0 / sub["price"].to_numpy(float)[idx].prod(axis=1)))
        elif len(sub):
            sub["_no"] = (sub["side"] == "no").astype(int)
            sub = sub.sort_values(["price", "_no", "ticker"], ascending=[False, False, True])
            if sh["K"] == 1:
                row = sub.iloc[0]
                shape_hold_n = 1
                shape_hit = float(row["hit"])
                shape_price = float(row["price"])
                shape_payout = 1.0 / shape_price if shape_price else None
            else:
                g = sub.drop_duplicates("game_key")
                if len(g) >= sh["K"]:
                    top = g.sort_values(["price", "_no", "ticker"], ascending=[False, False, True]).head(int(sh["K"]))
                    shape_hold_n = 1
                    shape_hit = float(top["hit"].min())
                    shape_price = float(top["price"].prod())
                    shape_payout = 1.0 / shape_price if shape_price else None
        shape_rows.append(dict(
            kind=kind, target_payout=sh["target_payout"], selection=sh["selection"], pool=pool,
            floor=sh["floor"], K=sh["K"],
            disc_n_tickets=sh["disc_n_tickets"], disc_n_legs=sh.get("disc_n_legs"),
            disc_P_zero=sh["disc_P_zero"],
            disc_implied=sh["disc_implied"], disc_median_payout=sh["disc_median_payout"],
            disc_edge=sh["disc_edge"], disc_q=sh["disc_q"],
            disc_folds_tested=sh["disc_folds_tested"],
            disc_folds_same_sign=sh["disc_folds_same_sign"],
            holdout_n_tickets=shape_hold_n, holdout_hit=shape_hit,
            holdout_price=shape_price, holdout_payout=shape_payout,
            holdout_P_zero=shape_p0, holdout_implied=shape_implied,
            holdout_median_payout=shape_med_pay,
            holdout_games=int(sub["game_key"].nunique()) if len(sub) else 0,
            verdict="INCONCLUSIVE",
        ))
    shape_df = pd.DataFrame(shape_rows)
    shape_df.to_csv(WORK / "frozen_ticket_shapes_holdout.csv", index=False)

    holdout_results = {
        "lane": "GB200-027-R2 C_frontier NFL",
        "phase": "holdout",
        "holdout_legs": int(len(h)),
        "holdout_dates": int(h.date.nunique()),
        "holdout_games": int(h.game_key.nunique()),
        "holdout_overall_hit": float(h.hit.mean()),
        "holdout_overall_price": float(h.price.mean()),
        "verdict_counts_per_leg": out_df["verdict"].value_counts().to_dict(),
        "per_leg": out_df.to_dict(orient="records"),
        "ticket_shapes": shape_df.to_dict(orient="records"),
    }
    with open(WORK / "holdout_eval.json", "w") as fh:
        json.dump(holdout_results, fh, indent=1, default=float)

    # append summary to shared GB-200 ledger (append-only)
    disc_sum = json.load(open(WORK / "summary_discovery.json"))
    record = {
        "recorded_pt": "2026-12-30 10:55",
        "lane": "freebuff",
        "key": "GB200-027-R2:NFL_C_frontier",
        "theme": "C_frontier NFL refill pass 2 (empirical ticket frontier + filtered frontier + new band per-leg rules + red-team)",
        "sport": "NFL",
        "refill_pass": 2,
        "new_variants_defined": int(disc_sum["variants_defined"]),
        "new_variants_evaluable": int(disc_sum["variants_evaluable"]),
        "variant_breakdown": disc_sum["variant_breakdown"],
        "duplicates_skipped": int(disc_sum["duplicates_skipped"]),
        "bh_q10_new_pass": int(disc_sum["bh_pass_q10"]),
        "bonferroni_pass": int(disc_sum["bonf_pass"]),
        "candidates_frozen": int(disc_sum["frozen_per_leg_u1_count"]),
        "shapes_frozen": int(len(frozen["frozen_ticket_shapes"])),
        "holdout_dates": sorted(h.date.unique().tolist()),
        "holdout_legs": int(len(h)),
        "holdout_games": int(h.game_key.nunique()),
        "holdout_verdicts_per_leg": holdout_results["verdict_counts_per_leg"],
        "research_only": True,
    }
    with open(SHARED_LEDGER, "a") as fh:
        fh.write(json.dumps(record) + "\n")

    print("holdout verdicts:", holdout_results["verdict_counts_per_leg"])
    print(out_df[["rule", "direction", "disc_n", "disc_hit", "disc_price", "folds_tested",
                  "folds_same_sign", "holdout_n", "holdout_hit", "holdout_price", "verdict"]].to_string(index=False))
    print("\nTicket shapes holdout:")
    print(shape_df[["target_payout", "selection", "pool", "floor", "K", "disc_P_zero",
                    "disc_median_payout", "holdout_n_tickets", "verdict"]].to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["discovery", "holdout"], required=True)
    args = ap.parse_args()
    if args.phase == "discovery":
        run_discovery()
    else:
        run_holdout()


if __name__ == "__main__":
    main()
