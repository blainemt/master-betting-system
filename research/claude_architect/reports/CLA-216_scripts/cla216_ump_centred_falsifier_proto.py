#!/usr/bin/env python3
"""CLA-216 prototype: centred as-of plate-umpire indices, the centring gate (G1)
and the both-tails falsification pair (G4).

STATUS: NEVER EXECUTED. Python was refused in the parallel runner on 2026-12-27.
Written against column names read from scripts, not from the tables themselves.
Read-only: parquet in, one JSON out beside this file. No database, no network.

Inputs (pass paths on the command line):
  games   : one row per game with game_pk, official_date, season, hp_ump_id,
            total_runs, close_total   (close_total may be null)
Output:
  out_ump_centred_falsifier.json
"""
import json
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

K_RUNS = 365.0        # shrink constant in games for a runs index (CLA-096 implied value)
MIN_PRIOR = 20        # umpire needs this many earlier plate games to be evaluated
BLEND_GAMES = 150     # early-season blend of the league mean with last season's final mean


def asof_centred_index(df, value_col, k):
    """Index per game = sum of the umpire's earlier CENTRED residuals / (n + k).

    The residual is centred on the league mean as of the day before (season to date,
    blended with last season's final mean over the first BLEND_GAMES games).
    State is read before a date's games are added, so same-date games never feed each other.
    """
    df = df.sort_values(["official_date", "game_pk"]).reset_index(drop=True)
    idx = np.full(len(df), np.nan)
    n_prior = np.zeros(len(df))
    ump_sum, ump_n = defaultdict(float), defaultdict(int)
    sea_sum, sea_n, last_final = defaultdict(float), defaultdict(int), {}
    for d, rows in df.groupby("official_date", sort=True):
        season = int(rows["season"].iloc[0])
        n_s = sea_n[season]
        cur = sea_sum[season] / n_s if n_s else np.nan
        prev = last_final.get(season - 1, np.nan)
        w_prev = max(0.0, 1.0 - n_s / BLEND_GAMES)
        if np.isnan(cur):
            league = prev
        elif np.isnan(prev):
            league = cur
        else:
            league = w_prev * prev + (1.0 - w_prev) * cur
        pending = []
        for i, r in rows.iterrows():
            u = r["hp_ump_id"]
            if pd.notna(u):
                idx[i] = ump_sum[u] / (ump_n[u] + k)
                n_prior[i] = ump_n[u]
            v = r[value_col]
            if pd.notna(v):
                pending.append((u, float(v)))
        for u, v in pending:                      # update AFTER scoring the date
            sea_sum[season] += v
            sea_n[season] += 1
            if pd.notna(u) and not np.isnan(league):
                ump_sum[u] += v - league
                ump_n[u] += 1
        last_final[season] = sea_sum[season] / max(sea_n[season], 1)
    out = df.copy()
    out["idx"] = idx
    out["n_prior"] = n_prior
    return out


def g1_centring(df):
    """G1: index mean within 0.05 SD of zero per season; experience buckets within 0.10 SD."""
    ev = df[df["n_prior"] >= 1]
    sd = float(ev["idx"].std())
    by_season = {int(s): float(g["idx"].mean() / sd) for s, g in ev.groupby("season")}
    bins = pd.cut(df["n_prior"], [-1, 19, 59, 10 ** 6], labels=["0-19", "20-59", "60+"])
    bucket = {str(b): float(g["idx"].mean() / sd) for b, g in df.groupby(bins, observed=True)}
    gap = max(bucket.values()) - min(bucket.values())
    ok = all(abs(v) <= 0.05 for v in by_season.values()) and gap <= 0.10
    return dict(sd=sd, season_mean_over_sd=by_season, bucket_mean_over_sd=bucket,
                bucket_gap_sd=float(gap), g1_pass=bool(ok))


def clustered_diff(y, grp_a, grp_b, cluster):
    """Difference of means a - b with a date-clustered standard error (points)."""
    d = pd.DataFrame(dict(y=y, a=grp_a, b=grp_b, c=cluster))
    ma, mb = d.loc[d.a, "y"].mean(), d.loc[d.b, "y"].mean()
    na, nb = d.a.sum(), d.b.sum()
    d["infl"] = np.where(d.a, (d.y - ma) / na, 0.0) - np.where(d.b, (d.y - mb) / nb, 0.0)
    se = float(np.sqrt((d.groupby("c")["infl"].sum() ** 2).sum()))
    return dict(diff_pp=100 * float(ma - mb), se_pp=100 * se, n_a=int(na), n_b=int(nb))


def g4_falsifier(df, under_cushion=6.5, over_cushion=4.5):
    """G4: low-run umpires must help the under tail and hurt the over floor."""
    ev = df[(df["n_prior"] >= MIN_PRIOR) & df["close_total"].notna()].copy()
    rung_u = np.ceil(ev["close_total"] + under_cushion - 0.5) + 0.5     # first X.5 at or above
    rung_o = np.floor(ev["close_total"] - over_cushion - 0.5) + 0.5     # last X.5 at or below
    ev["hit_under"] = (ev["total_runs"] < rung_u).astype(float)
    ev["hit_over"] = (ev["total_runs"] > rung_o).astype(float)
    res = {}
    for season, g in ev.groupby("season"):
        earlier = ev[ev["season"] < season]["idx"]
        if len(earlier) < 300:
            continue
        lo_cut, hi_cut = earlier.quantile([1 / 3, 2 / 3])           # cuts from earlier seasons only
        low, high = (g["idx"] <= lo_cut).values, (g["idx"] >= hi_cut).values
        du = clustered_diff(g["hit_under"].values, low, high, g["official_date"].values)
        do = clustered_diff(g["hit_over"].values, low, high, g["official_date"].values)
        res[int(season)] = dict(under=du, over=do, sum_pp=du["diff_pp"] + do["diff_pp"],
                                mean_shift_consistent=bool(du["diff_pp"] > 0 and do["diff_pp"] < 0))
    passed = len(res) >= 2 and all(v["mean_shift_consistent"] for v in res.values())
    return dict(by_season=res, g4_pass=bool(passed))


def main(games_path):
    g = pd.read_parquet(games_path)
    g["r_close"] = g["total_runs"] - g["close_total"]
    scored = asof_centred_index(g, "r_close", K_RUNS)
    out = dict(schema="cla216_centred_falsifier_v1", rows=int(len(scored)),
               g1=g1_centring(scored), g4=g4_falsifier(scored))
    with open("out_ump_centred_falsifier.json", "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(dict(g1_pass=out["g1"]["g1_pass"], g4_pass=out["g4"]["g4_pass"])))


if __name__ == "__main__":
    main(sys.argv[1])
