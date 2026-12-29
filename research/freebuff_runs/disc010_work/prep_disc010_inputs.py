#!/usr/bin/env python3
"""DISC-010 input prep (lightweight, local).

Read-only: reads derived parquet files only (no *.db is opened).
Writes small CSV pools + halt-event JSON into
research/freebuff_runs/disc010_work/agent37_in/ for the Agent37 sweep.

Pools:
  - consensus_main legs from fs_parlay_legs.parquet (real-vig book consensus
    asks, NBA, seasons 2023-24, 2024-25, 2025-26). Columns used: season, date,
    ask, hit. Nov 28-29 excluded (same convention as FBQ-303). The leg `date`
    column is used as the pre-built slate key; no UTC [:10] slicing is done here.
  - Dec-2026 real Kalshi asks from fbq404_work/shadow_sim.parquet (10 slate
    dates only -> inadmissible for verdict under n_days >= 14; forward check).
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "disc010_work"
IN = WORK / "agent37_in"
LEGS = HERE / "fs_parlay_legs.parquet"
SHADOW = HERE / "fbq404_work" / "shadow_sim.parquet"
BAD_MMDD = {"11-28", "11-29"}

IN.mkdir(parents=True, exist_ok=True)

legs = pd.read_parquet(LEGS, columns=["season", "date", "ask", "hit", "price_source"])
legs = legs[legs.price_source == "consensus_main"]
legs = legs[~legs.date.astype(str).str[5:10].isin(BAD_MMDD)]
legs = legs[legs.ask.between(0.05, 0.95) & legs.hit.isin([0, 1])]
meta = {}
for season, g in legs.groupby("season"):
    g = g.sort_values(["date"]).reset_index(drop=True)
    out = g[["date", "ask", "hit"]].copy()
    out["ask"] = out["ask"].astype(float).round(4)
    out["hit"] = out["hit"].astype(int)
    fn = IN / f"pool_{season}.csv"
    out.to_csv(fn, index=False)
    meta[str(season)] = {
        "file": fn.name, "n_legs": int(len(out)), "n_dates": int(out.date.nunique()),
        "date_min": str(out.date.min()), "date_max": str(out.date.max()),
        "realized_hit_minus_ask_pp": round(100 * float((out.hit - out.ask).mean()), 3),
    }

sh = pd.read_parquet(SHADOW, columns=["slate_date", "ask", "hit", "series"])
sh = sh[sh.hit.isin([0, 1])]
sh = sh.sort_values("slate_date").reset_index(drop=True)
shout = sh.rename(columns={"slate_date": "date"})[["date", "ask", "hit"]]
shout["ask"] = shout["ask"].astype(float).round(4)
shout.to_csv(IN / "pool_dec2026_kalshi.csv", index=False)
meta["dec2026_kalshi"] = {
    "file": "pool_dec2026_kalshi.csv", "n_legs": int(len(shout)),
    "n_dates": int(shout.date.nunique()), "date_min": str(shout.date.min()),
    "date_max": str(shout.date.max()),
    "realized_hit_minus_ask_pp": round(100 * float((shout.hit - shout.ask).mean()), 3),
}

# Halt-event list. Only halt-class events enter the hazard. 'verified' = fetched
# from a primary/news page in this session; otherwise cited from discovery only.
events = [
    {"date": "2026-06-29", "state": "MI", "event": "temporary restraining order vs Kalshi sports contracts",
     "class": "halt", "verified": False,
     "source": "michigan.gov TRO PDF cited in discovery (PDF not machine-readable in session)"},
    {"date": "2026-12-14", "state": "MA", "event": "SJC upholds preliminary injunction barring sports event contracts; stay lifted",
     "class": "halt", "verified": True,
     "source": "https://abcnews.com/US/massachusetts-court-blocks-kalshi-offering-sports-betting-state/story?id=138913306 ; https://www.wgbh.org/news/local/2026-12-14/high-court-upholds-order-barring-kalshi-sports-event-contracts"},
    {"date": "2026-12-02", "state": "NY", "event": "court bars sports bets for users under 21 (age restriction)",
     "class": "age_restriction_not_halt", "verified": False,
     "source": "reuters URL in discovery (HTTP 401 in session)"},
    {"date": "2026-12-03", "state": "CA", "event": "AG lawsuit filed",
     "class": "lawsuit_not_halt", "verified": False,
     "source": "oag.ca.gov URL in discovery (not fetched)"},
]

# Bayesian Poisson hazard (weekly), Gamma(a0, b0) prior, fitted only on events
# dated BEFORE the walk-forward cut 2026-12-01 (no Nov 28-29 fitting).
a0, b0_weeks = 0.5, 52.0
exposure_start, cut = pd.Timestamp("2026-01-01"), pd.Timestamp("2026-12-01")
train_weeks = (cut - exposure_start).days / 7.0
k_train = sum(1 for e in events if e["class"] == "halt" and pd.Timestamp(e["date"]) < cut)
lam_cal = (a0 + k_train) / (b0_weeks + train_weeks)
test_end = pd.Timestamp("2026-12-27")
test_weeks = (test_end - cut).days / 7.0
k_test = sum(1 for e in events if e["class"] == "halt" and cut <= pd.Timestamp(e["date"]) <= test_end)
hazard = {
    "prior": {"a0": a0, "b0_weeks": b0_weeks},
    "fit_window": [str(exposure_start.date()), str(cut.date())],
    "fit_weeks": round(train_weeks, 2), "fit_events": k_train,
    "lambda_per_week_posterior": round(lam_cal, 5),
    "lambda_per_year": round(lam_cal * 52.18, 3),
    "walk_forward_test_window": [str(cut.date()), str(test_end.date())],
    "test_weeks": round(test_weeks, 2), "test_events": k_test,
    "expected_test_events": round(lam_cal * test_weeks, 4),
    "note": "Only 2 halt-class events in 2026; hazard is weakly identified. Venue-wide halts have 0 observed events; grid covers them.",
}

(IN / "halt_events.json").write_text(json.dumps({"events": events, "hazard": hazard}, indent=2))
(IN / "pool_meta.json").write_text(json.dumps(meta, indent=2))
print(json.dumps({"pools": meta, "hazard": hazard}, indent=2))
