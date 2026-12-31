#!/usr/bin/env python3
"""GB200-027-R3 C_frontier (NFL only): legs-vs-payout frontier, refill pass 3.

Research only. Reads derived research extracts read-only. No DB writes, no bets,
no orders, no git operations.

Two phases:
  discovery : reads only is_holdout == 0 rows (and U2, which has no holdout rows).
              Builds NEW frontier families (selection-aware top-ask slate
              frontier; new filtered pools from prior per-leg leads), NEW per-leg
              rules in the 80-95% band (exact mask-hash deduped against prior
              NFL lanes), and red-team controls. Writes frozen_candidates.json.
  holdout   : reads only is_holdout == 1 rows, scores the frozen U1 rules ONCE.

New relative to GB200-027-R2 (random-subset empirical + pooled hypergeometric
frontier, 2,420 variants):
  * selection-aware frontier: per slate date, top-K highest-ask legs from distinct
    games (one leg per game by max ask) -> one deterministic ticket per date.
  * new filtered pools: U1 prop_recyds_no / pregame_no / band_side_no /
    side_no_prot_false; U2 recyds_yes_q_gt20 / passyds_yes_q_ge15 /
    player_yes_q_ge20 / yardage_yes_q_ge20 / side_no_not30.
  * new U1/U2 per-leg rules (red-team splits of 025-R3 leads and 027 R2 leads).
  * red-team controls: leg-selection rules, drop-top-slates, capacity table.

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
WORK = ROOT / "research/freebuff_runs/gb200_027_r3_nfl_c_frontier_work"
WORK.mkdir(parents=True, exist_ok=True)
R2_DIR = ROOT / "research/freebuff_runs/gb200_027_r2_nfl_c_frontier_work"
R1_DIR = ROOT / "research/freebuff_runs/gb200_027_nfl_c_frontier_work"
REFILL1_DIR = ROOT / "research/freebuff_runs/00_FBQ-GB200-026-R1_nfl_B_nearlocks_work"
REFILL2_DIR = ROOT / "research/freebuff_runs/00_FBQ-GB200-026-R2_nfl_B_nearlocks_work"
R3_025_DIR = ROOT / "research/freebuff_runs/gb200_025_r3_work"

SEED = 20261230
B_BOOT = 2000
HOLDOUT_START = "2026-12-28"

U1_FOLDS = [
    ("2026-10-29", "2026-11-15"),
    ("2026-11-21", "2026-12-17"),
    ("2026-12-21", "2026-12-27"),
]
U1_SLATE_FOLDS = [
    ("2026-10-29", "2026-11-15"),
    ("2026-11-16", "2026-12-21"),
    ("2026-12-22", "2026-12-31"),
]
U2_FOLDS = [
    ("2026-09-27", "2026-10-25"),
    ("2026-10-26", "2026-11-22"),
    ("2026-11-23", "2026-12-26"),
]

rng_local = np.random.default_rng(SEED + 27)


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r2 = _load_module(R2_DIR / "gb200_027_r2_frontier.py", "gb200_027_r2_mod")
a2 = _load_module(REFILL2_DIR / "refill2_atoms.py", "gb200_026_r2_atoms")


# ---------------------------------------------------------------------------
# Loading / derived fields
# ---------------------------------------------------------------------------
def derive_u1(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy().reset_index(drop=True)
    d["date"] = pd.to_datetime(d["placed_date"]).dt.strftime("%Y-%m-%d")
    d["hit"] = d["hit"].astype(int)
    d["price"] = d["price"].astype(float)
    d["game_key"] = d["game_key"].astype(str)
    d["series"] = d["series"].astype(str)
    d["mtype"] = d["mtype"].astype(str)
    d["side"] = d["side"].astype(str).str.lower()
    d["prot_bool"] = d["prot"].astype(str).str.lower().eq("true")
    d["prot_false"] = d["prot"].astype(str).str.lower().eq("false")
    d["live_false_b"] = d["live"].notna() & d["live"].astype(str).str.lower().eq("false")
    d["live_missing_b"] = d["live"].isna()
    d["live_state"] = np.where(d["live_missing_b"], "unknown",
                               np.where(d["live_false_b"], "pregame", "live"))
    d["not_prop_recyds_no"] = ~((d["mtype"] == "prop_recyds") & (d["side"] == "no"))
    d["weekday"] = pd.to_datetime(d["date"]).dt.day_name().str[:3]
    d["month"] = d["date"].str[5:7]
    d["placed_is_weekend"] = pd.to_datetime(d["date"]).dt.dayofweek.isin([5, 6])
    d["is_prop"] = d["mtype"].str.startswith("prop")
    d["model_present"] = d["model_p"].notna()
    d["cal_present"] = d["cal_p"].notna()
    d["injury_missing"] = d["injury_status"].isna()
    d["player_present"] = d["player"].notna() & (d["player"].astype(str).str.len() > 0)
    gd = d["game_key"].map(a2.game_date_from_key)
    d["game_date"] = gd
    d["slate_date"] = pd.Series(gd, index=d.index).fillna(d["date"]).astype(str)
    d["days_before_game"] = (pd.to_datetime(gd, errors="coerce")
                             - pd.to_datetime(d["placed_date"], errors="coerce")).dt.days
    d["slate_n_games"] = d.groupby("date")["game_key"].transform("nunique")
    if "ticket_n_legs" not in d.columns:
        d["ticket_n_legs"] = d.groupby("ticket")["ticket"].transform("size")
    if "game_n_legs" not in d.columns:
        d["game_n_legs"] = d.groupby("game_key")["game_key"].transform("size")
    if "slate_n_legs" not in d.columns:
        d["slate_n_legs"] = d.groupby("date")["date"].transform("size")
    d["ticker"] = d["market_ticker"].astype(str)
    return d


def derive_u2(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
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
    d["quote_at_30"] = d["quote_time"].round(2) == 30.0
    d["leg_type"] = d["leg_type"].astype(str)
    d["stat_family"] = d["stat_family"].astype(str)
    d["ticker"] = d["kalshi_ticker"].astype(str)
    d["game_n_legs"] = d.groupby("game_key")["game_key"].transform("size")
    d["slate_n_legs"] = d.groupby("date")["date"].transform("size")
    d["player_n_legs"] = d.groupby(["game_key", "player"])["player"].transform("size")
    return d


def load_u1(phase: str) -> pd.DataFrame:
    raw = r2.load_raw_u1(phase)
    if phase == "discovery":
        return derive_u1(r2.prepare_u1_discovery(raw))
    return derive_u1(raw)


def load_u2() -> pd.DataFrame:
    raw = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
    raw = raw[raw["sport"].astype(str).str.upper() == "NFL"].copy().reset_index(drop=True)
    assert (raw["date"].astype(str) < HOLDOUT_START).all(), "U2 unexpectedly has holdout rows"
    return derive_u2(raw)


# ---------------------------------------------------------------------------
# Pool definitions (shared by discovery & holdout)
# ---------------------------------------------------------------------------
def u1_pools(d: pd.DataFrame):
    band = (d["price"] >= 0.80) & (d["price"] <= 0.95)
    sn = d["side"] == "no"
    pre = d["live_state"] == "pregame"
    recyds_no = (d["mtype"] == "prop_recyds") & sn
    return [
        ("prop_recyds_no", recyds_no.to_numpy(bool)),
        ("pregame_no", (pre & sn).to_numpy(bool)),
        ("band_side_no", (band & sn).to_numpy(bool)),
        ("side_no_prot_false", (sn & d["prot_false"]).to_numpy(bool)),
    ]


def u2_pools(d: pd.DataFrame):
    ser = d["series"]
    side = d["side"]
    qm = d["quote_time"]
    lt = d["leg_type"]
    return [
        ("recyds_yes_q_gt20", ((ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20)).to_numpy(bool)),
        ("passyds_yes_q_ge15", ((ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 15)).to_numpy(bool)),
        ("player_yes_q_ge20", ((lt == "player_yes") & (qm >= 20)).to_numpy(bool)),
        ("yardage_yes_q_ge20", (ser.isin(["KXNFLRECYDS", "KXNFLPASSYDS"]) & (side == "yes") & (qm >= 20)).to_numpy(bool)),
        ("side_no_not30", ((side == "no") & (~d["quote_at_30"])).to_numpy(bool)),
    ]


# ---------------------------------------------------------------------------
# New per-leg rules
# ---------------------------------------------------------------------------
def build_u1_new_rules(d: pd.DataFrame):
    p = d["price"]
    band = (p >= 0.80) & (p <= 0.95)
    sn = d["side"] == "no"
    sy = d["side"] == "yes"
    pre = d["live_state"] == "pregame"
    live_ = d["live_state"] == "live"
    unk = d["live_state"] == "unknown"
    pf = d["prot_false"]
    mt = d["mtype"]
    ser = d["series"]
    mp = d["model_present"]
    cal = d["cal_present"]
    dbg = d["days_before_game"]
    rules = [
        ("band80_95 & live=pregame & side=no", band & pre & sn),
        ("band80_95 & live=pregame & side=no & price>=0.90", band & pre & sn & (p >= 0.90)),
        ("band80_95 & live=pregame & side=no & price<0.90", band & pre & sn & (p < 0.90)),
        ("band80_95 & live=pregame & side=yes", band & pre & sy),
        ("band80_95 & live=unknown", band & unk),
        ("band80_95 & live=true", band & live_),
        ("band80_95 & side=no & prot=false & price>=0.85", band & sn & pf & (p >= 0.85)),
        ("band80_95 & side=no & price>=0.90", band & sn & (p >= 0.90)),
        ("band80_95 & series=KXNFLTD & side=no", band & (ser == "KXNFLTD") & sn),
        ("band80_95 & series=KXNFLTD & side=no & price>=0.85", band & (ser == "KXNFLTD") & sn & (p >= 0.85)),
        ("band80_95 & series=KXNFLTD & side=no & price>=0.90", band & (ser == "KXNFLTD") & sn & (p >= 0.90)),
        ("band80_95 & mtype=prop_rshyds & side=no", band & (mt == "prop_rshyds") & sn),
        ("band80_95 & mtype=prop_passyds & side=no", band & (mt == "prop_passyds") & sn),
        ("band80_95 & mtype=prop_rec & side=no & price<0.90", band & (mt == "prop_rec") & sn & (p < 0.90)),
        ("band80_95 & side=no & model_p absent", band & sn & (~mp)),
        ("band80_95 & side=no & model_p present", band & sn & mp),
        ("band80_95 & side=no & model_p>=price", band & sn & mp & (d["model_p"] >= p)),
        ("band80_95 & side=no & model_p<price", band & sn & mp & (d["model_p"] < p)),
        ("band80_95 & model_p>=price", band & mp & (d["model_p"] >= p)),
        ("band80_95 & model_p<price", band & mp & (d["model_p"] < p)),
        ("band80_95 & cal_p present & cal_p>=price", band & cal & (d["cal_p"] >= p)),
        ("band80_95 & days_before_game==0", band & (dbg == 0)),
        ("band80_95 & days_before_game>=1", band & (dbg >= 1)),
        ("band80_95 & side=no & days_before_game==0", band & sn & (dbg == 0)),
        ("band80_95 & side=no & ticket_n_legs>=10", band & sn & (d["ticket_n_legs"] >= 10)),
        ("band80_95 & side=no & ticket_n_legs<=3", band & sn & (d["ticket_n_legs"] <= 3)),
        ("band80_95 & side=no & placed_is_weekend", band & sn & d["placed_is_weekend"]),
        ("band80_95 & side=no & slate_n_games>=5", band & sn & (d["slate_n_games"] >= 5)),
        ("band80_95 & side=no & game_n_legs>=20", band & sn & (d["game_n_legs"] >= 20)),
        ("band80_95 & side=no & injury_missing", band & sn & d["injury_missing"]),
        ("band80_95 & player present & side=no", band & d["player_present"] & sn),
        ("band80_95 & side=yes & live=pregame", band & sy & pre),
        ("band80_95 & side=yes & mtype=prop_td", band & sy & (mt == "prop_td")),
        ("band80_95 & side=yes & mtype=prop_recyds", band & sy & (mt == "prop_recyds")),
        ("band80_95 & side=yes & series=KXNFLRECYDS", band & sy & (ser == "KXNFLRECYDS")),
        ("band80_95 & side=no & series=KXNFLRECYDS", band & sn & (ser == "KXNFLRECYDS")),
        ("band80_95 & side=yes & series=KXNFLPASSYDS", band & sy & (ser == "KXNFLPASSYDS")),
        ("band80_95 & side=yes & series=KXNFLRSHYDS", band & sy & (ser == "KXNFLRSHYDS")),
        ("band80_95 & side=no & series=KXNFLRSHYDS", band & sn & (ser == "KXNFLRSHYDS")),
        ("band80_95 & price>=0.94 & price<0.95", band & (p >= 0.94) & (p < 0.95)),
        ("band80_95 & price>=0.93 & price<0.94", band & (p >= 0.93) & (p < 0.94)),
        ("price>=0.90 & price<=0.95 & side=no & mtype=prop_recyds",
         (p >= 0.90) & (p <= 0.95) & sn & (mt == "prop_recyds")),
        ("price>=0.90 & side=no & not_prop_recyds_no & live=pregame",
         (p >= 0.90) & sn & d["not_prop_recyds_no"] & pre),
        ("band80_95 & side=no & prot=false & live=pregame", band & sn & pf & pre),
        ("band80_95 & n_tickets==1 & side=no & price>=0.90", band & (d["n_tickets"] == 1) & sn & (p >= 0.90)),
        ("band80_95 & side=no & game_n_legs<=5", band & sn & (d["game_n_legs"] <= 5)),
        ("band80_95 & side=no & month=Nov", band & sn & (d["month"] == "11")),
        ("band80_95 & side=no & placed_date>=2026-12-01", band & sn & (d["date"] >= "2026-12-01")),
    ]
    return [(n, np.asarray(m, bool)) for n, m in rules]


def build_u2_new_rules(d: pd.DataFrame):
    ask = d["ask"]
    side = d["side"]
    ser = d["series"]
    sf = d["stat_family"]
    lt = d["leg_type"]
    qm = d["quote_time"]
    w = d["width"]
    num = d["num"]
    q20 = qm >= 20
    q15 = qm >= 15
    not30 = ~d["quote_at_30"]
    at30 = d["quote_at_30"]
    yds = ser.isin(["KXNFLRECYDS", "KXNFLPASSYDS"])
    rules = [
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & quote_time!=30m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & not30),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & ask<=0.88", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (ask <= 0.88)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & ask<=0.89", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (ask <= 0.89)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>=15m & quote_time!=30m", (ser == "KXNFLRECYDS") & (side == "yes") & q15 & not30),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>=45m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 45)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>=60m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm >= 60)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time in (20,30]m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (qm <= 30)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time<=15m & quote_time!=30m", (ser == "KXNFLRECYDS") & (side == "yes") & (qm <= 15) & not30),
        ("U2 series=KXNFLRECYDS & side=yes & width<=1c & quote_time>20m", (ser == "KXNFLRECYDS") & (side == "yes") & (w <= 1.05) & (qm > 20)),
        ("U2 series=KXNFLRECYDS & side=yes & game_n_legs>=70", (ser == "KXNFLRECYDS") & (side == "yes") & (d["game_n_legs"] >= 70)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>=20m & month=Oct", (ser == "KXNFLRECYDS") & (side == "yes") & q20 & (d["month"] == "10")),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & line>=60", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (num >= 60)),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & line<60", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (num < 60)),
        ("U2 series=KXNFLPASSYDS & side=yes & quote_time>=15m & quote_time!=30m", (ser == "KXNFLPASSYDS") & (side == "yes") & q15 & not30),
        ("U2 series=KXNFLPASSYDS & side=yes & quote_time>=15m & ask<=0.88", (ser == "KXNFLPASSYDS") & (side == "yes") & q15 & (ask <= 0.88)),
        ("U2 series=KXNFLPASSYDS & side=yes & quote_time>=15m & quote_time!=30m & ask<=0.90", (ser == "KXNFLPASSYDS") & (side == "yes") & q15 & not30 & (ask <= 0.90)),
        ("U2 series=KXNFLPASSYDS & side=yes & quote_time>=45m", (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 45)),
        ("U2 series=KXNFLPASSYDS & side=yes & ask<=0.88 & quote_time>=20m", (ser == "KXNFLPASSYDS") & (side == "yes") & (ask <= 0.88) & q20),
        ("U2 series=KXNFLPASSYDS & side=yes & quote_time>=15m & month=Oct", (ser == "KXNFLPASSYDS") & (side == "yes") & q15 & (d["month"] == "10")),
        ("U2 series in yardage & side=yes & quote_time>=15m", yds & (side == "yes") & q15),
        ("U2 series in yardage & side=yes & quote_time>=20m", yds & (side == "yes") & q20),
        ("U2 leg_type=player_yes & quote_time>=15m", (lt == "player_yes") & q15),
        ("U2 leg_type=player_yes & quote_time>=45m", (lt == "player_yes") & (qm >= 45)),
        ("U2 leg_type=player_yes & quote_time>=20m & quote_time!=30m", (lt == "player_yes") & q20 & not30),
        ("U2 leg_type=player_yes & quote_time>=20m & ask<=0.88", (lt == "player_yes") & q20 & (ask <= 0.88)),
        ("U2 quote_time>=20m & side=yes & ask<=0.88", q20 & (side == "yes") & (ask <= 0.88)),
        ("U2 quote_time>20m & side=yes", (qm > 20) & (side == "yes")),
        ("U2 quote_time>=45m & side=yes", (qm >= 45) & (side == "yes")),
        ("U2 quote_time>=15m & side=yes", q15 & (side == "yes")),
        ("U2 quote_at_30m & side=no & ask<=0.90", at30 & (side == "no") & (ask <= 0.90)),
        ("U2 quote_at_30m & side=no & stat_family=Receiving", at30 & (side == "no") & (sf == "Receiving")),
        ("U2 quote_at_30m & side=no & month>=Nov", at30 & (side == "no") & (d["month"] >= "11")),
        ("U2 quote_time>30m & side=no", (qm > 30) & (side == "no")),
        ("U2 quote_time>=60m & side=no", (qm >= 60) & (side == "no")),
        ("U2 quote_time>=20m & side=no & quote_time!=30m", q20 & (side == "no") & not30),
        ("U2 game_n_legs>=70 & side=yes & quote_time>=20m", (d["game_n_legs"] >= 70) & (side == "yes") & q20),
        ("U2 game_n_legs>=70 & side=yes & ask<=0.88", (d["game_n_legs"] >= 70) & (side == "yes") & (ask <= 0.88)),
        ("U2 game_n_legs<70 & side=yes & quote_time>=20m", (d["game_n_legs"] < 70) & (side == "yes") & q20),
        ("U2 ask>=0.91 & side=yes & quote_time>=20m", (ask >= 0.91) & (side == "yes") & q20),
        ("U2 stat_family=Passing & side=yes & quote_time>=15m & quote_time!=30m", (sf == "Passing") & (side == "yes") & q15 & not30),
        ("U2 stat_family=Receiving & side=yes & quote_time>20m & quote_time!=30m", (sf == "Receiving") & (side == "yes") & (qm > 20) & not30),
        ("U2 series=KXNFLREC & side=yes & quote_time>=20m", (ser == "KXNFLREC") & (side == "yes") & q20),
        ("U2 series=KXNFLREC & side=yes & ask<=0.88", (ser == "KXNFLREC") & (side == "yes") & (ask <= 0.88)),
        ("U2 series=KXNFLRECYDS & side=no & quote_time>=20m", (ser == "KXNFLRECYDS") & (side == "no") & q20),
        ("U2 series=KXNFLRECYDS & side=no & ask>=0.91", (ser == "KXNFLRECYDS") & (side == "no") & (ask >= 0.91)),
        ("U2 series=KXNFLPASSYDS & side=no & quote_time>=20m", (ser == "KXNFLPASSYDS") & (side == "no") & q20),
        ("U2 width<=1c & side=yes & quote_time>=20m", (w <= 1.05) & (side == "yes") & q20),
        ("U2 quote_time<=10m & side=no & ask>=0.91", (qm <= 10) & (side == "no") & (ask >= 0.91)),
        ("U2 weekday in Mon/Thu & side=no & quote_time>=20m", d["weekday"].isin(["Mon", "Thu"]) & (side == "no") & q20),
        ("U2 month>=Nov & side=yes & quote_time>=20m", (d["month"] >= "11") & (side == "yes") & q20),
        ("U2 series=KXNFLRECYDS & side=yes & quote_time>20m & month=Nov", (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & (d["month"] == "11")),
    ]
    return [(n, np.asarray(m, bool)) for n, m in rules]


# ---------------------------------------------------------------------------
# New selection-aware frontier: per slate, top-K highest-ask legs (distinct games)
# ---------------------------------------------------------------------------
def _empty_frontier_row(kind, universe, pool_name, floor, K, rule_prefix):
    return dict(
        kind=kind, universe=universe, sport="NFL", pool=pool_name,
        rule=f"{rule_prefix}|{pool_name}|floor>={floor:.2f}|K={K}",
        floor=floor, K=K, n_legs=None, n_tickets=0, n_dates=0, hits=0,
        P_zero=None, implied_mean=None, median_payout=None, mean_payout=None,
        gross_ev_multiple=None, edge=None, p_value=None, p_one_sided=None,
        p_edge_date=None, folds_tested=0, folds_same_sign=0,
        min_fold_edge=None, max_fold_edge=None, evaluable=False)


def top_ask_frontier(df, universe, pool_name, floors, ks, date_col, folds):
    rows = []
    for floor in floors:
        elig = df[(df["price"] >= floor) & df["price"].notna()].copy()
        if len(elig) == 0:
            for K in ks:
                rows.append(_empty_frontier_row("top_ask_slate", universe, pool_name, floor, K, "topask"))
            continue
        elig["_no"] = (elig["side"] == "no").astype(int)
        if "ticker" not in elig.columns:
            elig["ticker"] = elig["market_ticker"].astype(str)
        elig = elig.sort_values(["price", "_no", "ticker"], ascending=[False, False, True])
        ded = elig.drop_duplicates("game_key", keep="first")
        date_groups = []
        for dt, g in ded.groupby(date_col, sort=False):
            date_groups.append((str(dt), g.sort_values(["price", "_no", "ticker"], ascending=[False, False, True])))
        for K in ks:
            date_stats = []
            payouts = []
            for dt, g in date_groups:
                if len(g) < K:
                    continue
                top = g.head(K)
                h = float(top["hit"].min())
                pr = float(top["price"].prod())
                po = 1.0 / pr
                date_stats.append((dt, h, pr))
                payouts.append(po)
            n = len(date_stats)
            if n == 0:
                rows.append(_empty_frontier_row("top_ask_slate", universe, pool_name, floor, K, "topask"))
                continue
            p0 = sum(x[1] for x in date_stats) / n
            implied = sum(x[2] for x in date_stats) / n
            edge = p0 - implied
            pay = np.array(payouts, float)
            ds = np.array([[x[1], x[2]] for x in date_stats], float)
            if n >= 2:
                idx = rng_local.integers(0, n, size=(B_BOOT, n))
                bh = ds[:, 0][idx].sum(axis=1)
                bi = ds[:, 1][idx].sum(axis=1)
                eb = (bh - bi) / n
                p_one, p_two = r2.pvals_from_boot(eb)
            else:
                p_one = p_two = float("nan")
            fold_edges = []
            folds_tested = 0
            folds_same = 0
            for lo, hi in folds:
                fn = 0
                fh = 0.0
                fi = 0.0
                for dt, h, pr in date_stats:
                    if lo <= dt <= hi:
                        fn += 1
                        fh += h
                        fi += pr
                if fn >= 5:
                    fe = fh / fn - fi / fn
                    fold_edges.append(fe)
                    folds_tested += 1
                    if (edge >= 0 and fe > 0) or (edge < 0 and fe < 0):
                        folds_same += 1
            rows.append(dict(
                kind="top_ask_slate", universe=universe, sport="NFL", pool=pool_name,
                rule=f"topask|{pool_name}|floor>={floor:.2f}|K={K}",
                floor=floor, K=K, n_legs=None, n_tickets=int(n), n_dates=int(n),
                hits=int(sum(x[1] for x in date_stats)),
                P_zero=float(p0), implied_mean=float(implied),
                median_payout=float(np.median(pay)), mean_payout=float(pay.mean()),
                gross_ev_multiple=None, edge=float(edge),
                p_value=p_two, p_one_sided=p_one, p_edge_date=p_two,
                folds_tested=folds_tested, folds_same_sign=folds_same,
                min_fold_edge=min(fold_edges) if fold_edges else None,
                max_fold_edge=max(fold_edges) if fold_edges else None,
                evaluable=bool(n >= 5),
            ))
    return rows


# ---------------------------------------------------------------------------
# Prior mask hashes & rule strings (dedupe against all prior NFL lanes)
# ---------------------------------------------------------------------------
def collect_prior_strings():
    strings = set()
    csv_paths = [
        REFILL1_DIR / "refill1_real_ledger.csv", REFILL1_DIR / "refill1_kalshi_ledger.csv",
        REFILL2_DIR / "refill2_real_ledger.csv", REFILL2_DIR / "refill2_kalshi_ledger.csv",
        ROOT / "research/freebuff_runs/00_FBQ-GB200-025_work/gb200_025_final_ledger.csv",
        ROOT / "research/freebuff_runs/gb200_025_r1_work/out/r1_final_ledger.csv",
        ROOT / "research/freebuff_runs/gb200_025_r2_work/out/r2_final_ledger.csv",
        R3_025_DIR / "out/r3_final_ledger.csv",
        ROOT / "research/freebuff_runs/00_FBQ-GB200-032-R1_refill3_work/gb200_032_r1_refill3_calib.py",
    ]
    for fp in csv_paths:
        if not fp.exists() or fp.suffix != ".csv":
            continue
        try:
            x = pd.read_csv(fp, usecols=lambda c: c in ["rule", "variant"])
            for col in ["rule", "variant"]:
                if col in x.columns:
                    strings |= set(x[col].dropna().astype(str))
        except Exception:
            pass
    for fp in [R1_DIR / "gb200_027_variant_ledger.jsonl", R2_DIR / "r2_variant_ledger.jsonl",
               ROOT / "research/freebuff_runs/00_FBQ-GB200-026_nfl_B_nearlocks_work/discovery_variants_ledger.jsonl"]:
        if fp.exists():
            try:
                x = pd.read_json(fp, lines=True)
                if "rule" in x.columns:
                    strings |= set(x["rule"].dropna().astype(str))
            except Exception:
                pass
    return strings


def prior_u1_hashes(u1, raw_u1):
    hashes, band_hashes, prior_strings = r2.prior_u1_hashes(u1, collect_prior_strings())
    band_mask = ((u1["price"] >= 0.80) & (u1["price"] <= 0.95)).to_numpy(bool)
    band_idx = u1.index[band_mask]
    # 026-R2 real masks
    try:
        d2 = a2.prepare_real2(raw_u1.copy())
        led = pd.read_csv(REFILL2_DIR / "refill2_real_ledger.csv", usecols=["rule"])
        for r in led["rule"].astype(str):
            try:
                m = np.asarray(a2.mask_for(d2, r), bool)
                if len(m) == len(u1):
                    hashes.add(hashlib.md5(m.tobytes()).hexdigest())
            except Exception:
                pass
    except Exception as e:
        print("warn 026-R2 real masks:", e)
    # 025-R3 band masks
    try:
        mod = _load_module(R3_025_DIR / "gb200_025_r3_nfl_band_refill.py", "g025r3u1")
        n, conds = mod.build_u1()
        dm = (n["_holdout"] == 0).to_numpy()
        nd = n.loc[dm].reset_index(drop=True)
        tickers_ok = (len(nd) == int(band_mask.sum()) and
                      (nd["market_ticker"].astype(str).to_numpy()
                       == u1.loc[band_idx, "market_ticker"].astype(str).to_numpy()).all())
        if tickers_ok:
            for _, m in conds:
                mm = np.asarray(m, bool)[dm]
                band_hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
        else:
            print("warn 025-R3 band alignment failed; relying on rule strings")
    except Exception as e:
        print("warn 025-R3 U1 masks:", e)
    # 027-R2 new rules
    try:
        for _, m in r2.build_u1_new_rules(u1):
            mm = np.asarray(m, bool)
            hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
            if not bool(mm[~band_mask].any()):
                band_hashes.add(hashlib.md5(mm[band_mask].tobytes()).hexdigest())
    except Exception as e:
        print("warn 027-R2 U1 masks:", e)
    return hashes, band_hashes, prior_strings


def prior_u2_hashes(u2):
    hashes, prior_strings = r2.prior_u2_hashes(u2, collect_prior_strings())
    # 026-R2 kalshi masks
    try:
        raw_k = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
        raw_k = raw_k[raw_k["sport"].astype(str).str.upper() == "NFL"].copy().reset_index(drop=True)
        k2 = a2.prepare_kalshi(raw_k)
        led = pd.read_csv(REFILL2_DIR / "refill2_kalshi_ledger.csv", usecols=["rule"])
        aligned = len(k2) == len(u2) and (k2["kalshi_ticker"].astype(str).to_numpy()
                                          == u2["kalshi_ticker"].astype(str).to_numpy()).all()
        if aligned:
            for r in led["rule"].astype(str):
                try:
                    m = np.asarray(a2.kalshi_mask_for(k2, r), bool)
                    hashes.add(hashlib.md5(m.tobytes()).hexdigest())
                except Exception:
                    pass
        else:
            print("warn 026-R2 kalshi alignment failed; relying on rule strings")
    except Exception as e:
        print("warn 026-R2 kalshi masks:", e)
    # 025-R3 U2 masks
    try:
        mod = _load_module(R3_025_DIR / "gb200_025_r3_nfl_band_refill.py", "g025r3u2")
        k, conds = mod.build_u2()
        aligned = len(k) == len(u2) and (k["kalshi_ticker"].astype(str).to_numpy()
                                         == u2["kalshi_ticker"].astype(str).to_numpy()).all()
        if aligned:
            for _, m in conds:
                mm = np.asarray(m, bool)
                if len(mm) == len(u2):
                    hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
        else:
            print("warn 025-R3 U2 alignment failed; relying on rule strings")
    except Exception as e:
        print("warn 025-R3 U2 masks:", e)
    # 027-R2 new rules
    try:
        for _, m in r2.build_u2_new_rules(u2):
            mm = np.asarray(m, bool)
            hashes.add(hashlib.md5(mm.tobytes()).hexdigest())
    except Exception as e:
        print("warn 027-R2 U2 masks:", e)
    return hashes, prior_strings


# ---------------------------------------------------------------------------
# Red-team controls
# ---------------------------------------------------------------------------
def r2_weighted_stat(df, pool_mask, floor, K, date_col="date"):
    """Replicate R2 empirical_frontier weighting: all combos if C(G,K)<=300 else 300 random."""
    sub = df.loc[np.asarray(pool_mask, bool) & (df["price"] >= floor)].copy()
    if len(sub) == 0:
        return dict(n_tickets=0, n_dates=0, P_zero=None, implied_mean=None, median_payout=None, edge=None)
    sub["_no"] = (sub["side"] == "no").astype(int)
    if "ticker" not in sub.columns:
        sub["ticker"] = sub["market_ticker"].astype(str)
    sub = sub.sort_values(["price", "_no", "ticker"], ascending=[False, False, True])
    ded = sub.drop_duplicates("game_key", keep="first")
    rng_s = np.random.default_rng(SEED + 555)
    n_tot = 0.0
    h_tot = 0.0
    si_tot = 0.0
    pays = []
    n_dates = 0
    for dt, g in ded.groupby(date_col, sort=False):
        G = len(g)
        if G < K:
            continue
        n_dates += 1
        hits = g["hit"].to_numpy(float)
        prices = g["price"].to_numpy(float)
        if math.comb(G, K) <= 300:
            idx = np.array(list(itertools.combinations(range(G), K)), dtype=int)
        else:
            scores = rng_s.random((300, G))
            idx = np.argpartition(-scores, K - 1, axis=1)[:, :K]
        th = hits[idx].min(axis=1)
        pr = prices[idx].prod(axis=1)
        n_tot += len(th)
        h_tot += float(th.sum())
        si_tot += float(pr.sum())
        pays.append(1.0 / pr)
    if n_tot == 0:
        return dict(n_tickets=0, n_dates=0, P_zero=None, implied_mean=None, median_payout=None, edge=None)
    allp = np.concatenate(pays)
    return dict(n_tickets=int(n_tot), n_dates=n_dates, P_zero=float(h_tot / n_tot),
                implied_mean=float(si_tot / n_tot), edge=float(h_tot / n_tot - si_tot / n_tot),
                median_payout=float(np.median(allp)))


def slate_ticket_stat(df, pool_mask, floor, K, leg_select="max_ask", seed=0, n_draws=300, date_col="date"):
    """Per slate date: one leg per game by leg_select, then K-leg tickets."""
    sub = df.loc[np.asarray(pool_mask, bool) & (df["price"] >= floor)].copy()
    if len(sub) == 0:
        return dict(n_tickets=0, n_dates=0, P_zero=None, implied_mean=None, median_payout=None, edge=None)
    sub["_no"] = (sub["side"] == "no").astype(int)
    if "ticker" not in sub.columns:
        sub["ticker"] = sub["market_ticker"].astype(str)
    rng_s = np.random.default_rng(seed + 991)
    per_date = []
    for dt, g in sub.groupby(date_col, sort=False):
        if leg_select == "max_ask":
            g2 = g.sort_values(["price", "_no", "ticker"], ascending=[False, False, True]).drop_duplicates("game_key")
        elif leg_select == "min_ask":
            g2 = g.sort_values(["price", "_no", "ticker"], ascending=[True, False, True]).drop_duplicates("game_key")
        elif leg_select == "random_leg":
            g2 = g.sample(frac=1.0, random_state=int(rng_s.integers(0, 10 ** 6))).drop_duplicates("game_key")
        else:
            g2 = g.sort_values(["price", "_no", "ticker"], ascending=[False, False, True]).drop_duplicates("game_key")
        if len(g2) < K:
            continue
        if leg_select == "top_k_games":
            g3 = g2.sort_values(["price", "_no", "ticker"], ascending=[False, False, True]).head(K)
            h = float(g3["hit"].min())
            pr = float(g3["price"].prod())
            po = 1.0 / pr
            per_date.append((str(dt), 1, h, pr, h * po, po))
            continue
        G = len(g2)
        hits = g2["hit"].to_numpy(float)
        prices = g2["price"].to_numpy(float)
        n_draw = n_draws
        r = np.random.default_rng(seed + 12345 + abs(hash(str(dt))) % 100000)
        idx = np.array([r.choice(G, size=K, replace=False) for _ in range(n_draw)])
        th = hits[idx].min(axis=1)
        pr = prices[idx].prod(axis=1)
        po = 1.0 / pr
        per_date.append((str(dt), n_draw, float(th.sum()), float(pr.sum()),
                         float((th * po).sum()), float(np.median(po))))
    if len(per_date) == 0:
        return dict(n_tickets=0, n_dates=0, P_zero=None, implied_mean=None, median_payout=None, edge=None)
    n = sum(x[1] for x in per_date)
    h = sum(x[2] for x in per_date)
    si = sum(x[3] for x in per_date)
    sr = sum(x[4] for x in per_date)
    med = float(np.median([x[5] for x in per_date]))
    return dict(n_tickets=int(n), n_dates=len(per_date), P_zero=float(h / n),
                implied_mean=float(si / n), edge=float(h / n - si / n),
                median_payout=med, gross_ev=float(sr / n - 1.0))


def ticket_selection_controls(u1, u2, pool_name, floor, K, universe="U1", date_col=None):
    df = u1 if universe == "U1" else u2
    if date_col is None:
        date_col = "slate_date" if universe == "U1" else "date"
    pools = dict(u1_pools(df)) if universe == "U1" else dict(u2_pools(df))
    pm = pools[pool_name] if pool_name in pools else (np.ones(len(df), bool) if pool_name == "unfiltered"
                                                       else ((df["price"] >= 0.80) & (df["price"] <= 0.95)).to_numpy(bool))
    out = {}
    for sel in ["max_ask", "min_ask", "random_leg", "top_k_games"]:
        seeds = [1, 2, 3] if sel == "random_leg" else [0]
        for s in seeds:
            key = f"{sel}" if sel != "random_leg" else f"random_leg_s{s}"
            out[key] = slate_ticket_stat(df, pm, floor, K, leg_select=sel, seed=s, date_col=date_col)
    # drop top slates by ticket count (based on max_ask draw distribution)
    sub = df.loc[pm & (df["price"] >= floor)].copy()
    sub["_no"] = (sub["side"] == "no").astype(int)
    if "ticker" not in sub.columns:
        sub["ticker"] = sub["market_ticker"].astype(str)
    sub = sub.sort_values(["price", "_no", "ticker"], ascending=[False, False, True]).drop_duplicates([date_col, "game_key"])
    cnt = sub.groupby(date_col).size().sort_values(ascending=False)
    top_dates = cnt[cnt >= K].index.tolist()
    for ndrop in [1, 2, 3]:
        if len(top_dates) <= ndrop:
            continue
        drop = set(top_dates[:ndrop])
        keep = ~sub[date_col].isin(drop)
        sub2 = sub.loc[keep].copy()
        mask2 = np.zeros(len(df), bool)
        mask2[sub2.index.to_numpy()] = True
        out[f"drop_top{ndrop}_slates"] = slate_ticket_stat(df, mask2, floor, K, leg_select="max_ask", seed=0, date_col=date_col)
    return out


def pooled_lodo_diag(df, mask, floor, K, date_col="date"):
    sub = df.loc[np.asarray(mask, bool) & (df["price"] >= floor)].copy()
    N = len(sub)
    if N < K:
        return dict(n_legs=N, P_zero=None, edge=None, n_dates=0)
    H = int(sub["hit"].sum())
    prices = sub["price"].to_numpy(float)
    # exact P0
    p0 = 0.0 if H < K else float(np.prod([(H - i) / (N - i) for i in range(K)]))
    # mean implied product via elementary symmetric poly (approx 1000 draws)
    r = np.random.default_rng(SEED + K * 31)
    idx = r.integers(0, N, size=(1000, K))
    implied = float(np.mean(prices[idx].prod(axis=1)))
    edge = p0 - implied
    dts = sorted(sub[date_col].astype(str).unique())
    lodo = []
    for dt in dts:
        s2 = sub[sub[date_col].astype(str) != dt]
        N2 = len(s2)
        if N2 < K:
            continue
        H2 = int(s2["hit"].sum())
        p02 = 0.0 if H2 < K else float(np.prod([(H2 - i) / (N2 - i) for i in range(K)]))
        lodo.append(float(p02 - implied))
    return dict(n_legs=N, P_zero=float(p0), implied_mean=implied, edge=float(edge),
                n_dates=len(dts), lodo_edge_min=(min(lodo) if lodo else None),
                lodo_edge_max=(max(lodo) if lodo else None))


# ---------------------------------------------------------------------------
# Discovery phase
# ---------------------------------------------------------------------------
def run_discovery():
    rng_local = np.random.default_rng(SEED + 27)

    raw_u1 = r2.load_raw_u1("discovery")
    u1 = load_u1("discovery")
    u2 = load_u2()
    print(f"U1 discovery: {len(u1)} legs, {u1.date.nunique()} dates, {u1.game_key.nunique()} games")
    print(f"U2: {len(u2)} legs, {u2.date.nunique()} dates, {u2.game_key.nunique()} games")

    ledger_rows = []
    skipped = []

    # ---- 1) new filtered frontier cells via R2 empirical + pooled methods
    u1_floors = [0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95]
    u2_floors = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95]
    t_ks = [1, 2, 3, 4, 5, 6, 8, 10, 12]
    p_ks_u1 = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 17, 20]
    p_ks_u2 = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20]

    for pool_name, pmask in u1_pools(u1):
        sub = u1.loc[pmask]
        ledger_rows.extend(r2.empirical_frontier(sub, "U1", pool_name, u1_floors, t_ks, "slate_date", U1_SLATE_FOLDS))
        ledger_rows.extend(r2.pooled_frontier(sub, "U1", pool_name, u1_floors, p_ks_u1, "slate_date", U1_SLATE_FOLDS))
    for pool_name, pmask in u2_pools(u2):
        sub = u2.loc[pmask]
        ledger_rows.extend(r2.empirical_frontier(sub, "U2", pool_name, u2_floors, t_ks, "date", U2_FOLDS))
        ledger_rows.extend(r2.pooled_frontier(sub, "U2", pool_name, u2_floors, p_ks_u2, "date", U2_FOLDS))
    print("new filtered frontier cells:", len(ledger_rows))

    # ---- 2) new top-ask slate selection frontier (unfiltered)
    u1_top_floors = [0.80, 0.85, 0.90, 0.92, 0.93, 0.94, 0.95]
    u2_top_floors = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95]
    all_u1 = np.ones(len(u1), bool)
    all_u2 = np.ones(len(u2), bool)
    top_rows_u1 = top_ask_frontier(u1, "U1", "unfiltered", u1_top_floors, t_ks, "slate_date", U1_SLATE_FOLDS)
    top_rows_u2 = top_ask_frontier(u2, "U2", "unfiltered", u2_top_floors, t_ks, "date", U2_FOLDS)
    ledger_rows.extend(top_rows_u1)
    ledger_rows.extend(top_rows_u2)
    print("top-ask frontier cells:", len(top_rows_u1) + len(top_rows_u2))

    # ---- 3) capacity table (descriptive)
    cap = []
    for uname, df, floors in [("U1", u1, u1_top_floors), ("U2", u2, u2_top_floors)]:
        dcol = "slate_date" if uname == "U1" else "date"
        for fl in floors:
            sub = df[df["price"] >= fl]
            by_date = sub.groupby(dcol)["game_key"].nunique()
            for K in [3, 5, 6, 8, 10, 12]:
                cap.append(dict(universe=uname, floor=fl, K=K,
                                max_games=int(by_date.max()) if len(by_date) else 0,
                                n_dates_ge_K=int((by_date >= K).sum()),
                                n_legs=int(len(sub))))
    pd.DataFrame(cap).to_csv(WORK / "capacity_table.csv", index=False)

    # ---- 4) new per-leg rules with exact mask dedupe
    u1_prior_hashes, u1_band_hashes, u1_prior_strings = prior_u1_hashes(u1, raw_u1)
    u2_prior_hashes, u2_prior_strings = prior_u2_hashes(u2)
    print("prior U1 hashes:", len(u1_prior_hashes), "band hashes:", len(u1_band_hashes),
          "prior U2 hashes:", len(u2_prior_hashes))

    band_mask = ((u1["price"] >= 0.80) & (u1["price"] <= 0.95)).to_numpy(bool)
    new_seen = set()
    kept_u1 = []
    for name, m in build_u1_new_rules(u1):
        m = np.asarray(m, bool)
        h = hashlib.md5(m.tobytes()).hexdigest()
        inside_band = not bool(m[~band_mask].any())
        h_band = hashlib.md5(m[band_mask].tobytes()).hexdigest() if inside_band else None
        if (h in u1_prior_hashes or (h_band is not None and h_band in u1_band_hashes)
                or h in new_seen or name in u1_prior_strings):
            skipped.append(("U1", name))
            continue
        new_seen.add(h)
        kept_u1.append((name, m))
        rec = r2.eval_per_leg(u1, m, name, "U1", "per_leg_rule", "date", "game_key", U1_FOLDS)
        rec["evaluable"] = bool(rec["n"] > 0 and np.isfinite(rec.get("p_value", np.nan)))
        ledger_rows.append(rec)

    kept_u2 = []
    for name, m in build_u2_new_rules(u2):
        m = np.asarray(m, bool)
        h = hashlib.md5(m.tobytes()).hexdigest()
        if h in u2_prior_hashes or h in new_seen or name in u2_prior_strings:
            skipped.append(("U2", name))
            continue
        new_seen.add(h)
        kept_u2.append((name, m))
        rec = r2.eval_per_leg(u2, m, name, "U2", "per_leg_rule", "date", "game_key", U2_FOLDS)
        rec["evaluable"] = bool(rec["n"] > 0 and np.isfinite(rec.get("p_value", np.nan)))
        ledger_rows.append(rec)
    print("new per-leg kept: U1", len(kept_u1), "U2", len(kept_u2), "skipped", len(skipped))
    pd.DataFrame(skipped, columns=["universe", "rule"]).to_csv(WORK / "skipped_duplicates.csv", index=False)

    # ---- 5) BH across all new evaluable variants (finite p, n>0)
    led = pd.DataFrame(ledger_rows)
    led["p_value"] = pd.to_numeric(led.get("p_value"), errors="coerce")
    led["evaluable"] = led.get("evaluable", False).fillna(False).astype(bool)
    ev = led["evaluable"] & np.isfinite(led["p_value"].fillna(np.nan))
    qs = np.full(len(led), np.nan)
    qs[ev.to_numpy()] = r2.bh_q(led.loc[ev, "p_value"].to_numpy(float))
    led["q_bh"] = qs
    m_eval = int(ev.sum())
    led["bh_sig_q10"] = (led["q_bh"] <= 0.10)
    led["bonf_sig"] = (led["p_value"] <= 0.05 / max(m_eval, 1))
    led["direction"] = np.where(pd.to_numeric(led.get("edge"), errors="coerce").fillna(0) >= 0, "KEEP", "AVOID")
    led.to_json(WORK / "r3_variant_ledger.jsonl", orient="records", lines=True)
    with open(WORK / "r3_variant_ledger.json", "w") as fh:
        json.dump(led.to_dict(orient="records"), fh, default=float)

    # freeze selection (discovery only)
    pl = led[led["kind"] == "per_leg_rule"].copy()
    pl["edge_num"] = pd.to_numeric(pl["edge"], errors="coerce")
    pl["disc_qualified"] = (
        pl["bh_sig_q10"].astype(bool) & (pd.to_numeric(pl["folds_tested"], errors="coerce").fillna(0) >= 2)
        & (pd.to_numeric(pl["folds_same_sign"], errors="coerce").fillna(0) >= 2)
        & (pd.to_numeric(pl["n"], errors="coerce").fillna(0) >= 20)
    )
    u1_q = pl[(pl["universe"] == "U1") & pl["disc_qualified"]].sort_values(["q_bh", "edge_num"], ascending=[True, True])
    frozen_u1_q = u1_q["rule"].astype(str).tolist()[:25]
    u2_q = pl[(pl["universe"] == "U2") & pl["disc_qualified"]].sort_values(["q_bh", "edge_num"], ascending=[True, True])
    frozen_u2_q = u2_q["rule"].astype(str).tolist()[:25]

    # pre-registered red-team U1 rules (new rules only, scored once on holdout regardless of BH)
    prereg_names = [
        "band80_95 & live=pregame & side=no",
        "band80_95 & live=pregame & side=no & price>=0.90",
        "band80_95 & side=no & mtype=prop_recyds",
        "band80_95 & series=KXNFLTD & side=no",
        "band80_95 & side=no & price>=0.90",
        "band80_95 & side=yes & live=pregame",
        "band80_95 & side=no & prot=false & live=pregame",
        "band80_95 & series=KXNFLTD & side=no & price>=0.90",
    ]
    kept_u1_names = [n for n, _ in kept_u1]
    frozen_u1 = []
    for n in prereg_names + frozen_u1_q:
        if n in kept_u1_names and n not in frozen_u1:
            frozen_u1.append(n)

    # frozen shapes from NEW discovery only
    ticket_new = led[led["kind"] == "ticket_frontier"].copy()
    pooled_new = led[led["kind"] == "pooled_frontier"].copy()
    top_new = led[led["kind"] == "top_ask_slate"].copy()
    frozen_shapes = []
    for src_kind, sdf in [("top_ask_slate", top_new), ("ticket_slate_newpool", ticket_new),
                          ("pooled_newpool", pooled_new)]:
        if src_kind == "top_ask_slate":
            base = sdf[(sdf["universe"] == "U1") & sdf["evaluable"].astype(bool)]
            ncol, nmin, dmin = "n_tickets", 5, 5
        elif src_kind == "ticket_slate_newpool":
            base = sdf[(sdf["universe"] == "U1") & sdf["evaluable"].astype(bool)]
            ncol, nmin, dmin = "n_tickets", 50, 5
        else:
            base = sdf[(sdf["universe"] == "U1") & sdf["evaluable"].astype(bool)]
            ncol, nmin, dmin = "n_legs", 30, 5
        for target in [1.5, 2.0, 3.0]:
            cand = base[(pd.to_numeric(base["median_payout"], errors="coerce") >= target)
                        & (pd.to_numeric(base[ncol], errors="coerce") >= nmin)
                        & (pd.to_numeric(base["n_dates"], errors="coerce") >= dmin)]
            if len(cand) == 0:
                continue
            best = cand.sort_values(["P_zero", "edge"], ascending=[False, False]).iloc[0]
            frozen_shapes.append(dict(
                kind=src_kind, selection="max_P_zero", target_payout=target,
                pool=best["pool"], floor=float(best["floor"]), K=int(best["K"]),
                disc_n_tickets=int(pd.to_numeric(best.get("n_tickets"), errors="coerce") or 0),
                disc_n_legs=int(pd.to_numeric(best.get("n_legs"), errors="coerce")) if pd.notna(best.get("n_legs")) else 0,
                disc_n_dates=int(best["n_dates"]),
                disc_P_zero=float(best["P_zero"]), disc_implied=float(best["implied_mean"]),
                disc_median_payout=float(best["median_payout"]), disc_edge=float(best["edge"]),
                disc_p=float(best["p_value"]) if pd.notna(best["p_value"]) else None,
                disc_q=float(best["q_bh"]) if pd.notna(best["q_bh"]) else None,
                disc_folds_tested=int(pd.to_numeric(best["folds_tested"], errors="coerce") or 0),
                disc_folds_same_sign=int(pd.to_numeric(best["folds_same_sign"], errors="coerce") or 0),
            ))
            cand_pos = cand[pd.to_numeric(cand["edge"], errors="coerce") > 0]
            if len(cand_pos):
                best2 = cand_pos.sort_values(["edge", "P_zero"], ascending=[False, False]).iloc[0]
                frozen_shapes.append(dict(
                    kind=src_kind, selection="max_edge_positive", target_payout=target,
                    pool=best2["pool"], floor=float(best2["floor"]), K=int(best2["K"]),
                    disc_n_tickets=int(pd.to_numeric(best2.get("n_tickets"), errors="coerce") or 0),
                    disc_n_legs=int(pd.to_numeric(best2.get("n_legs"), errors="coerce")) if pd.notna(best2.get("n_legs")) else 0,
                    disc_n_dates=int(best2["n_dates"]),
                    disc_P_zero=float(best2["P_zero"]), disc_implied=float(best2["implied_mean"]),
                    disc_median_payout=float(best2["median_payout"]), disc_edge=float(best2["edge"]),
                    disc_p=float(best2["p_value"]) if pd.notna(best2["p_value"]) else None,
                    disc_q=float(best2["q_bh"]) if pd.notna(best2["q_bh"]) else None,
                    disc_folds_tested=int(pd.to_numeric(best2["folds_tested"], errors="coerce") or 0),
                    disc_folds_same_sign=int(pd.to_numeric(best2["folds_same_sign"], errors="coerce") or 0),
                ))

    # ---- 6) red-team diagnostics (controls, excluded from BH family)
    rt_rows = []
    u1_masks = dict(kept_u1)
    u2_masks = dict(kept_u2)
    u1_rt = [
        ("RT-U1 pregame_no band", "pregame_no"),
        ("RT-U1 pregame_no >=0.90", None),
        ("RT-U1 prop_recyds_no band", "prop_recyds_no"),
        ("RT-U1 band_side_no", "band_side_no"),
        ("RT-U1 prior_r1_bh ref", None),
        ("RT-U1 prior_025r3 pregameNO ref", None),
    ]
    band = (u1["price"] >= 0.80) & (u1["price"] <= 0.95)
    sn = u1["side"] == "no"
    pre = u1["live_state"] == "pregame"
    rt_masks = {
        "RT-U1 pregame_no band": band & pre & sn,
        "RT-U1 pregame_no >=0.90": (u1["price"] >= 0.90) & pre & sn,
        "RT-U1 prop_recyds_no band": band & (u1["mtype"] == "prop_recyds") & sn,
        "RT-U1 band_side_no": band & sn,
        "RT-U1 prior_r1_bh ref": (u1["price"] >= 0.95) & u1["not_prop_recyds_no"],
        "RT-U1 prior_025r3 pregameNO ref": (u1["live_false_b"]) & sn & (u1["price"] >= 0.90) & (u1["price"] <= 0.95) & (~u1["prot_bool"]),
    }
    for name, m in rt_masks.items():
        rt_rows.append(r2.redteam_diag(u1, m, name, "U1", "date", "game_key", "mtype"))
    qm = u2["quote_time"]
    ser = u2["series"]
    side = u2["side"]
    not30 = ~u2["quote_at_30"]
    u2_rt_masks = {
        "RT-U2 recyds_yes >20m": (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20),
        "RT-U2 recyds_yes >20m excl30": (ser == "KXNFLRECYDS") & (side == "yes") & (qm > 20) & not30,
        "RT-U2 passyds_yes >=15m": (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 15),
        "RT-U2 passyds_yes >=15m excl30": (ser == "KXNFLPASSYDS") & (side == "yes") & (qm >= 15) & not30,
        "RT-U2 player_yes >=20m": (u2["leg_type"] == "player_yes") & (qm >= 20),
        "RT-U2 30m side=no": u2["quote_at_30"] & (side == "no"),
        "RT-U2 30m side=no ask<=0.90": u2["quote_at_30"] & (side == "no") & (u2["ask"] <= 0.90),
    }
    for name, m in u2_rt_masks.items():
        rt_rows.append(r2.redteam_diag(u2, m, name, "U2", "date", "game_key", "player"))
    pd.DataFrame(rt_rows).to_csv(WORK / "redteam_diag.csv", index=False)

    # selection-rule controls on prior R2 best shape + new best 2x shape
    sel_controls = {}
    sel_controls["prior_r2_best_band80_95_floor085_K6"] = ticket_selection_controls(u1, u2, "band80_95", 0.85, 6, "U1")
    # decompose R2 1.5x headline: date slicing (placed_date vs ET slate_date) x weighting (R2 vs equal-weight)
    band_pm = ((u1["price"] >= 0.80) & (u1["price"] <= 0.95)).to_numpy(bool)
    sel_controls["r2_headline_decomposition"] = {
        "placed_date_r2_weighted": r2_weighted_stat(u1, band_pm, 0.85, 6, "date"),
        "placed_date_equal_weight": slate_ticket_stat(u1, band_pm, 0.85, 6, "max_ask", 0, 300, "date"),
        "slate_date_r2_weighted": r2_weighted_stat(u1, band_pm, 0.85, 6, "slate_date"),
        "slate_date_equal_weight": slate_ticket_stat(u1, band_pm, 0.85, 6, "max_ask", 0, 300, "slate_date"),
    }
    # new best U1 ticket shape at >=2x across new pools/topask
    cand_t = lead_all = pd.concat([ticket_new, top_new, pooled_new], ignore_index=True)
    cand_t = cand_t[(cand_t["universe"] == "U1") & cand_t["evaluable"].astype(bool)
                    & (pd.to_numeric(cand_t["median_payout"], errors="coerce") >= 2.0)]
    if len(cand_t):
        cand_t = cand_t.assign(edge_num=pd.to_numeric(cand_t["edge"], errors="coerce"))
        best_new = cand_t.sort_values(["P_zero", "edge_num"], ascending=[False, False]).iloc[0]
        if best_new["kind"] in ["ticket_frontier", "top_ask_slate"]:
            sel_controls["new_best_2x"] = dict(
                kind=best_new["kind"], pool=best_new["pool"], floor=float(best_new["floor"]),
                K=int(best_new["K"]),
                controls=ticket_selection_controls(u1, u2, str(best_new["pool"]), float(best_new["floor"]), int(best_new["K"]), "U1", "slate_date"),
            )
    sel_controls["prior_r2_pooled_band80_95_floor094_K15"] = pooled_lodo_diag(
        u1, ((u1["price"] >= 0.80) & (u1["price"] <= 0.95)).to_numpy(bool), 0.94, 15, "slate_date")
    sel_controls["prior_r2_pooled_unfiltered_floor094_K17"] = pooled_lodo_diag(
        u1, np.ones(len(u1), bool), 0.94, 17, "slate_date")
    # controls for new R3 shapes
    sel_controls["new_band_side_no_floor085_K6"] = ticket_selection_controls(
        u1, u2, "band_side_no", 0.85, 6, "U1", "slate_date")
    sel_controls["new_band_side_no_floor085_K8"] = ticket_selection_controls(
        u1, u2, "band_side_no", 0.85, 8, "U1", "slate_date")
    pm_pre = dict(u1_pools(u1))["pregame_no"]
    sel_controls["new_pregame_no_pool_floor088"] = {
        f"K={K}": pooled_lodo_diag(u1, pm_pre, 0.88, K, "slate_date")
        for K in [6, 10, 12, 17, 20]
    }
    # era check for live=unknown (are unknown-live legs all early dates?)
    unk = u1["live_state"] == "unknown"
    sel_controls["live_unknown_date_counts"] = {
        "dates": sorted(u1.loc[unk, "date"].unique().tolist()),
        "n_band": int((unk & (u1["price"] >= 0.80) & (u1["price"] <= 0.95)).sum()),
        "band_edge": float((u1.loc[unk & (u1["price"] >= 0.80) & (u1["price"] <= 0.95), "hit"].mean()
                            - u1.loc[unk & (u1["price"] >= 0.80) & (u1["price"] <= 0.95), "price"].mean())),
    }
    with open(WORK / "selection_controls.json", "w") as fh:
        json.dump(sel_controls, fh, indent=1, default=float)

    # summary
    summary = dict(
        lane="GB200-027-R3 C_frontier (NFL only)", phase="discovery", seed=SEED,
        bootstrap_resamples=B_BOOT,
        universes=dict(
            U1_discovery=dict(legs=int(len(u1)), dates=int(u1.date.nunique()),
                              slate_dates=int(u1.slate_date.nunique()),
                              legs_placed_ne_game_date=int((u1.date != u1.slate_date).sum()),
                              games=int(u1.game_key.nunique()),
                              hit=float(u1.hit.mean()), price=float(u1.price.mean()),
                              date_min=str(u1.date.min()), date_max=str(u1.date.max())),
            U2=dict(legs=int(len(u2)), dates=int(u2.date.nunique()),
                    games=int(u2.game_key.nunique()), hit=float(u2.hit.mean()),
                    price=float(u2.price.mean()), date_min=str(u2.date.min()),
                    date_max=str(u2.date.max())),
        ),
        variants_defined=int(len(led)),
        variants_evaluable=int(m_eval),
        variant_breakdown=led["kind"].value_counts().to_dict(),
        universe_breakdown=led["universe"].value_counts().to_dict(),
        new_u1_rules_defined=len(build_u1_new_rules(u1)),
        new_u1_rules_kept=len(kept_u1),
        new_u2_rules_defined=len(build_u2_new_rules(u2)),
        new_u2_rules_kept=len(kept_u2),
        duplicates_skipped=len(skipped),
        bh_pass_q10=int(led["bh_sig_q10"].sum()),
        bonf_pass=int(led["bonf_sig"].sum()),
        min_p_value=float(pd.to_numeric(led["p_value"], errors="coerce").min()),
        bh_pass_by_kind=led.groupby("kind")["bh_sig_q10"].sum().to_dict(),
        bh_pass_by_universe=led.groupby("universe")["bh_sig_q10"].sum().to_dict(),
        frozen_per_leg_u1_count=len(frozen_u1),
        frozen_per_leg_u2_count=len(frozen_u2_q),
        frozen_shapes=frozen_shapes,
        top_pooled_u1=pooled_new[(pooled_new["universe"] == "U1") & pooled_new["evaluable"].astype(bool)]
            .assign(edge_num=lambda x: pd.to_numeric(x["edge"], errors="coerce"))
            .sort_values(["edge_num"], ascending=False).head(10)
            [["rule", "pool", "floor", "K", "n_legs", "n_dates", "P_zero", "implied_mean", "median_payout", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"]]
            .to_dict(orient="records"),
    )
    with open(WORK / "summary_discovery.json", "w") as fh:
        json.dump(summary, fh, indent=1, default=float)

    frozen = dict(
        lane="GB200-027-R3 C_frontier NFL", phase="discovery",
        frozen_per_leg_u1=frozen_u1,
        frozen_per_leg_u2=frozen_u2_q,
        frozen_shapes=frozen_shapes,
        holdout_start=HOLDOUT_START,
    )
    with open(WORK / "frozen_candidates.json", "w") as fh:
        json.dump(frozen, fh, indent=1, default=float)

    print("variants defined", len(led), "evaluable", m_eval,
          "BH pass", int(led["bh_sig_q10"].sum()), "Bonf pass", int(led["bonf_sig"].sum()))
    print("frozen U1 rules:", len(frozen_u1), "U2 rules:", len(frozen_u2_q), "shapes:", len(frozen_shapes))
    print("BH by kind:", summary["bh_pass_by_kind"])
    print("BH by universe:", summary["bh_pass_by_universe"])
    top_u1 = led[(led["universe"] == "U1") & led["evaluable"].astype(bool)].copy()
    top_u1["edge_num"] = pd.to_numeric(top_u1["edge"], errors="coerce")
    print("\nU1 top |edge| new variants:")
    cols = [c for c in ["kind", "rule", "n", "n_tickets", "n_legs", "hit", "price", "P_zero", "implied_mean",
                        "median_payout", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"] if c in top_u1.columns]
    print(top_u1.reindex(top_u1["edge_num"].abs().sort_values(ascending=False).index).head(15)[cols].to_string(index=False))
    top_u2 = led[(led["universe"] == "U2") & (led["kind"] == "per_leg_rule") & led["evaluable"].astype(bool)].copy()
    if len(top_u2):
        top_u2["edge_num"] = pd.to_numeric(top_u2["edge"], errors="coerce")
        print("\nU2 top |edge| per-leg rules:")
        print(top_u2.reindex(top_u2["edge_num"].abs().sort_values(ascending=False).index).head(12)
              [["rule", "n", "hit", "price", "edge", "p_value", "q_bh", "folds_tested", "folds_same_sign"]].to_string(index=False))


# ---------------------------------------------------------------------------
# Holdout phase
# ---------------------------------------------------------------------------
def holdout_verdict(disc_qualified, disc_edge, hold_n, hold_hit, hold_price, hold_games, hold_dates, hold_ticket_n=None):
    if disc_qualified:
        if hold_ticket_n is not None:
            if hold_ticket_n >= 10 and hold_games >= 2 and hold_dates >= 2:
                return "CONFIRMED"
            return "INCONCLUSIVE"
        if hold_n >= 10 and hold_games >= 2 and hold_dates >= 2 and hold_price is not None:
            he = hold_hit - hold_price
            if (disc_edge >= 0 and he > 0) or (disc_edge < 0 and he < 0):
                return "CONFIRMED"
            return "NOT CONFIRMED"
        return "INCONCLUSIVE"
    return "NOT CONFIRMED"


def run_holdout():
    frozen = json.load(open(WORK / "frozen_candidates.json"))
    h = load_u1("holdout")
    print(f"U1 holdout: {len(h)} legs, {h.date.nunique()} dates, {h.game_key.nunique()} games")

    disc = pd.read_json(WORK / "r3_variant_ledger.jsonl", lines=True)
    u1_masks = dict(build_u1_new_rules(h))
    u2_masks = dict(build_u2_new_rules(load_u2()))  # U2 frozen rules not scored (no holdout rows)

    per_leg_out = []
    for rule in frozen["frozen_per_leg_u1"]:
        drow = disc[(disc["kind"] == "per_leg_rule") & (disc["universe"] == "U1") & (disc["rule"] == rule)]
        drow = drow.iloc[0] if len(drow) else None
        if drow is not None:
            disc_n = int(drow["n"]); disc_hit = float(drow["hit"]); disc_price = float(drow["price"])
            disc_edge = float(drow["edge"]); disc_p = float(drow["p_value"]) if pd.notna(drow["p_value"]) else None
            disc_q = float(drow["q_bh"]) if pd.notna(drow["q_bh"]) else None
            disc_vol = int(drow["folds_tested"]); disc_vs = int(drow["folds_same_sign"])
            disc_qual = bool(drow["bh_sig_q10"] and disc_vol >= 2 and disc_vs >= 2 and disc_n >= 20)
        else:
            disc_n = disc_hit = disc_price = disc_edge = disc_p = disc_q = None
            disc_vol = disc_vs = 0; disc_qual = False
        if rule not in u1_masks:
            continue
        m = u1_masks[rule]
        z = h.loc[m]
        hn = int(len(z))
        hh = float(z["hit"].mean()) if hn else None
        hp = float(z["price"].mean()) if hn else None
        he = (hh - hp) if hn else None
        hg = int(z["game_key"].nunique()) if hn else 0
        hd = int(z["date"].nunique()) if hn else 0
        v = holdout_verdict(disc_qual, disc_edge if disc_edge is not None else 0, hn, hh, hp, hg, hd)
        per_leg_out.append(dict(
            rule=rule, direction="KEEP" if (disc_edge or 0) >= 0 else "AVOID",
            disc_n=disc_n, disc_hit=disc_hit, disc_price=disc_price, disc_edge=disc_edge,
            disc_p=disc_p, disc_q=disc_q, folds_tested=disc_vol, folds_same_sign=disc_vs,
            disc_qualified=disc_qual, holdout_n=hn, holdout_hit=hh, holdout_price=hp,
            holdout_edge=he, holdout_games=hg, holdout_dates=hd, verdict=v,
        ))
    out_df = pd.DataFrame(per_leg_out)
    out_df.to_csv(WORK / "frozen_per_leg_holdout.csv", index=False)

    # ticket shapes holdout scoring (pool legs + ticket feasibility)
    shape_out = []
    pools_u1 = dict(u1_pools(h))
    for sh in frozen["frozen_shapes"]:
        pool_name = sh["pool"]; fl = float(sh["floor"]); K = int(sh["K"])
        if pool_name in pools_u1:
            pm = pools_u1[pool_name]
        elif pool_name == "unfiltered":
            pm = np.ones(len(h), bool)
        else:
            pm = ((h["price"] >= 0.80) & (h["price"] <= 0.95)).to_numpy(bool)
        sub = h.loc[pm & (h["price"] >= fl)]
        pn = int(len(sub))
        ph = float(sub["hit"].mean()) if pn else None
        pp = float(sub["price"].mean()) if pn else None
        pe = (ph - pp) if pn else None
        # holdout ticket feasibility (distinct games per date)
        if sh["kind"] == "top_ask_slate":
            # 1 top-ask ticket per date with >=K eligible games
            t_n = 0
            if pn:
                ded = sub.sort_values("price", ascending=False).drop_duplicates(["slate_date", "game_key"])
                cnt = ded.groupby("slate_date")["game_key"].nunique()
                t_n = int((cnt >= K).sum())
        else:
            # random-subset empirical ticket count on holdout: enumerate feasible dates
            t_n = 0
            if pn:
                ded = sub.sort_values("price", ascending=False).drop_duplicates(["slate_date", "game_key"])
                for dt, g in ded.groupby("slate_date"):
                    G = g["game_key"].nunique()
                    if G >= K:
                        t_n += int(math.comb(G, K)) if G <= 12 else 100
        disc_qual = bool(
            (sh.get("disc_q") is not None and sh["disc_q"] <= 0.10)
            and sh.get("disc_folds_tested", 0) >= 2 and sh.get("disc_folds_same_sign", 0) >= 2
            and (sh.get("disc_edge", 0) or 0) > 0
        )
        v = holdout_verdict(disc_qual, sh.get("disc_edge", 0), pn, ph, pp,
                            int(sub["game_key"].nunique()) if pn else 0,
                            int(sub["slate_date"].nunique()) if pn else 0, hold_ticket_n=t_n)
        shape_out.append(dict(
            kind=sh["kind"], selection=sh["selection"], target_payout=sh["target_payout"],
            pool=pool_name, floor=fl, K=K,
            disc_n_tickets=sh.get("disc_n_tickets"), disc_n_legs=sh.get("disc_n_legs"),
            disc_P_zero=sh.get("disc_P_zero"), disc_median_payout=sh.get("disc_median_payout"),
            disc_edge=sh.get("disc_edge"), disc_q=sh.get("disc_q"),
            disc_folds_tested=sh.get("disc_folds_tested"), disc_folds_same_sign=sh.get("disc_folds_same_sign"),
            disc_qualified=disc_qual,
            holdout_pool_n=pn, holdout_pool_hit=ph, holdout_pool_price=pp, holdout_pool_edge=pe,
            holdout_games=int(sub["game_key"].nunique()) if pn else 0,
            holdout_dates=int(sub["slate_date"].nunique()) if pn else 0,
            holdout_ticket_n=t_n, verdict=v,
        ))
    shape_df = pd.DataFrame(shape_out)
    shape_df.to_csv(WORK / "frozen_ticket_shapes_holdout.csv", index=False)

    res = dict(
        lane="GB200-027-R3 C_frontier NFL", phase="holdout",
        holdout_legs=int(len(h)), holdout_dates=int(h.date.nunique()),
        holdout_games=int(h.game_key.nunique()),
        holdout_overall_hit=float(h.hit.mean()),
        holdout_overall_price=float(h.price.mean()),
        verdict_counts_per_leg=out_df["verdict"].value_counts().to_dict() if len(out_df) else {},
        verdict_counts_shapes=shape_df["verdict"].value_counts().to_dict() if len(shape_df) else {},
        per_leg=out_df.to_dict(orient="records"),
        ticket_shapes=shape_df.to_dict(orient="records"),
    )
    with open(WORK / "holdout_eval.json", "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    # compact summary record (does not modify shared ledger)
    summary_record = dict(
        recorded_pt="2026-12-30 15:30",
        key="GB200-027-R3:NFL_C_frontier", sport="NFL", refill_pass=3,
        new_variants_defined=int(len(disc)), new_variants_evaluable=int(disc["evaluable"].sum()),
        bh_q10_new_pass=int(disc["bh_sig_q10"].sum()),
        bonferroni_pass=int(disc["bonf_sig"].sum()),
        holdout_legs=int(len(h)), holdout_dates=int(h.date.nunique()),
        holdout_games=int(h.game_key.nunique()),
        holdout_verdicts_per_leg=res["verdict_counts_per_leg"],
        research_only=True,
    )
    with open(WORK / "r3_summary_record.json", "w") as fh:
        json.dump(summary_record, fh, indent=1, default=float)

    print("holdout verdicts per-leg:", res["verdict_counts_per_leg"])
    if len(out_df):
        print(out_df[["rule", "direction", "disc_n", "disc_hit", "disc_price", "disc_q",
                      "holdout_n", "holdout_hit", "holdout_price", "verdict"]].to_string(index=False))
    print("\nTicket shapes holdout:")
    if len(shape_df):
        print(shape_df[["kind", "selection", "target_payout", "pool", "floor", "K",
                        "disc_P_zero", "disc_median_payout", "holdout_pool_n", "holdout_ticket_n",
                        "verdict"]].to_string(index=False))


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
