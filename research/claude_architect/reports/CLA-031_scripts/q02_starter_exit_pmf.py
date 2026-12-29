"""CLA-031 q02 (ticket T02): starter exit distributions and leash regimes, 2023-2026.

STATUS: DRAFT. Written by Claude Architect; NEVER EXECUTED (python was not runnable in the
authoring session). Freebuff must run, debug and verify before any number is quoted.

Answers, from cached box scores only:
  1. Empirical PMF of batters faced (BF), outs and pitches per start, by season.
  2. How much outs mass sits on inning boundaries (multiples of 3).
  3. Early-exit frequencies that floor every "lock" leg.
  4. Is K given BF more dispersed than binomial? (day-level "stuff" frailty check)
  5. Do short-leash regimes (IL return, low prior pitch count, first start) shift BF and K?

Read-only. No SQLite, no network, no writes.
Run from repo root:  python3 research/claude_architect/reports/CLA-031_scripts/q02_starter_exit_pmf.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path("research/freebuff_runs/fbq529_work")
SEASONS = [2023, 2024, 2025, 2026]
NUM = ["outs", "battersFaced", "numberOfPitches", "strikeOuts", "baseOnBalls",
       "intentionalWalks", "hits", "runs", "earnedRuns", "gamesStarted"]


def load():
    frames = []
    for y in SEASONS:
        b = pd.read_parquet(WORK / f"box_starters_{y}.parquet")
        g = pd.read_parquet(WORK / f"games_{y}.parquet")[["game_pk", "official_date", "game_utc"]]
        b = b.merge(g, on="game_pk", how="left")
        b["season"] = y
        frames.append(b)
    d = pd.concat(frames, ignore_index=True)
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[(d["gamesStarted"] >= 1) & d["battersFaced"].notna()].copy()
    d["date"] = pd.to_datetime(d["official_date"])
    d = d.sort_values(["pitcher_id", "date", "game_utc"]).reset_index(drop=True)
    grp = d.groupby("pitcher_id")
    d["prev_pitches"] = grp["numberOfPitches"].shift(1)
    d["prev_date"] = grp["date"].shift(1)
    d["rest_days"] = (d["date"] - d["prev_date"]).dt.days
    d["start_no_season"] = d.groupby(["pitcher_id", "season"]).cumcount() + 1
    d["roll5_pitches"] = grp["numberOfPitches"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    return d


def main():
    d = load()
    print("starter-games:", len(d), "by season:", d.groupby("season").size().to_dict())

    print("\n## 1. Per-start summary by season")
    print(d.groupby("season")[["battersFaced", "outs", "numberOfPitches", "strikeOuts",
                               "baseOnBalls"]].agg(["mean", "std"]).round(3).to_string())

    print("\n## 2. Outs PMF and inning-boundary mass")
    for y, z in d.groupby("season"):
        pmf = z["outs"].value_counts(normalize=True).sort_index()
        on3 = float(pmf[[o for o in pmf.index if o % 3 == 0]].sum())
        print(f"season {y}: share of starts ending on a multiple of 3 outs = {on3:.4f}")
        print("  P(outs=o), o=9..21:",
              {int(o): round(float(pmf.get(o, 0.0)), 4) for o in range(9, 22)})
        print("  P(outs>=15)=%.4f  P(outs>=18)=%.4f  P(outs>=21)=%.4f" % (
            (z["outs"] >= 15).mean(), (z["outs"] >= 18).mean(), (z["outs"] >= 21).mean()))

    print("\n## 3. Exit tails (these floor every lock leg)")
    rows = []
    for y, z in d.groupby("season"):
        rows.append(dict(season=y, n=len(z),
                         bf_le_9=(z["battersFaced"] <= 9).mean(),
                         bf_le_12=(z["battersFaced"] <= 12).mean(),
                         bf_le_14=(z["battersFaced"] <= 14).mean(),
                         bf_le_18=(z["battersFaced"] <= 18).mean(),
                         bf_ge_25=(z["battersFaced"] >= 25).mean(),
                         bf_ge_28=(z["battersFaced"] >= 28).mean(),
                         pit_ge_100=(z["numberOfPitches"] >= 100).mean(),
                         pit_ge_110=(z["numberOfPitches"] >= 110).mean()))
    print(pd.DataFrame(rows).round(4).to_string(index=False))
    print("K survival P(K>=k) by season:")
    print(pd.DataFrame({y: [(z["strikeOuts"] >= k).mean() for k in range(1, 13)]
                        for y, z in d.groupby("season")}, index=range(1, 13)).round(4).to_string())
    print("BB survival P(BB>=k) by season (official BB, includes intentional):")
    print(pd.DataFrame({y: [(z["baseOnBalls"] >= k).mean() for k in range(1, 7)]
                        for y, z in d.groupby("season")}, index=range(1, 7)).round(4).to_string())

    print("\n## 4. Dispersion of K given BF vs binomial (pooled pitchers, so heterogeneity in")
    print("   pitcher K-rate inflates the ratio; rerun within pitcher-season K-rate terciles)")
    d["k_rate_ps"] = (d.groupby(["pitcher_id", "season"])["strikeOuts"].transform("sum")
                      / d.groupby(["pitcher_id", "season"])["battersFaced"].transform("sum"))
    d["k_terc"] = pd.qcut(d["k_rate_ps"], 3, labels=["low", "mid", "high"])
    out = []
    for (t, bf), z in d[d["battersFaced"].between(15, 28)].groupby(["k_terc", "battersFaced"],
                                                                    observed=True):
        if len(z) < 150:
            continue
        p = z["strikeOuts"].sum() / z["battersFaced"].sum()
        out.append(dict(k_terc=t, bf=int(bf), n=len(z), mean_k=z["strikeOuts"].mean(),
                        var_k=z["strikeOuts"].var(), binom_var=bf * p * (1 - p),
                        ratio=z["strikeOuts"].var() / (bf * p * (1 - p))))
    print(pd.DataFrame(out).round(3).to_string(index=False))

    print("\n## 5. Leash regimes (features use prior starts only)")
    d["regime"] = "normal"
    d.loc[d["roll5_pitches"].notna() & (d["prev_pitches"] <= 70), "regime"] = "prev_pitches_le_70"
    d.loc[d["rest_days"] >= 12, "regime"] = "rest_ge_12d"
    d.loc[d["start_no_season"] == 1, "regime"] = "first_start_of_season"
    print(d.groupby("regime").agg(n=("outs", "size"), bf=("battersFaced", "mean"),
                                   pitches=("numberOfPitches", "mean"), outs=("outs", "mean"),
                                   k=("strikeOuts", "mean"), bb=("baseOnBalls", "mean"),
                                   bf_le_14=("battersFaced", lambda s: (s <= 14).mean()),
                                   outs_ge_18=("outs", lambda s: (s >= 18).mean())
                                   ).round(3).to_string())
    print("\nNaive leash proxy check: actual pitches minus prior-5-start mean, by regime")
    d["pc_dev"] = d["numberOfPitches"] - d["roll5_pitches"]
    print(d.groupby("regime")["pc_dev"].describe().round(2).to_string())


if __name__ == "__main__":
    main()
