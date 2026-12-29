#!/usr/bin/env python3
"""FBQ-870 ticket sweep for Agent37.

Reads only exported research files.  It writes compact JSON/CSV summaries to
AGENT37_OUTPUT_DIR; no database or live endpoint is opened.
"""
from __future__ import annotations

import json
import math
import os
import zlib
from pathlib import Path

import numpy as np
import pandas as pd


def normal_p(t):
    return math.erfc(abs(float(t)) / math.sqrt(2.0))


def cluster_stats(x, key):
    g = x.groupby(key, sort=False)["roi"].mean().to_numpy(float)
    if len(g) < 2:
        return float("nan"), float("nan"), int(len(g))
    se = float(np.std(g, ddof=1) / math.sqrt(len(g)))
    t = float(np.mean(g) / se) if se > 0 else float("nan")
    return se, t, int(len(g))


def choose_random(groups, k, rng):
    games = list(groups)
    if len(games) < k:
        return None
    chosen = rng.choice(games, size=k, replace=False)
    return [groups[g].iloc[int(rng.integers(len(groups[g])))] for g in chosen]


def choose_one_per_game(groups, k):
    if len(groups) < k:
        return None
    best = sorted((g.iloc[0] for g in groups.values()),
                  key=lambda r: (-float(r["ask"]), str(r["ticker"])))
    return best[:k]


def choose_anti(groups, k):
    """Prefer one leg per (two-hour ET slot, sport, direction) bucket."""
    if len(groups) < k:
        return None
    rows = sorted((r for g in groups.values() for _, r in g.iterrows()),
                  key=lambda r: (-float(r["ask"]), str(r["ticker"])))
    out, used_games, used_buckets = [], set(), set()
    for r in rows:
        bucket = (int(r["slot"]), str(r["sport"]), str(r["direction"]))
        game = str(r["game"])
        if game not in used_games and bucket not in used_buckets:
            out.append(r)
            used_games.add(game)
            used_buckets.add(bucket)
            if len(out) == k:
                return out
    # A 16-leg ticket can exceed the number of unique anti-correlation buckets;
    # complete it with the best unused-game legs while preserving the rule first.
    for r in rows:
        game = str(r["game"])
        if game not in used_games:
            out.append(r)
            used_games.add(game)
            if len(out) == k:
                return out
    return None


def make_ticket(rows, date, construction, k, idx):
    asks = np.asarray([float(r["ask"]) for r in rows], dtype=float)
    hits = np.asarray([int(r["outcome_hit"]) for r in rows], dtype=int)
    prod = float(np.prod(asks))
    return {
        "date": date,
        "construction": construction,
        "k": k,
        "ticket_index": idx,
        "anchor_game": sorted(str(r["game"]) for r in rows)[0],
        "prod_ask": prod,
        "hit": int(hits.all()),
    }


def main():
    inp = Path(os.environ["AGENT37_INPUT_DIR"])
    out = Path(os.environ["AGENT37_OUTPUT_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    if not (inp / "kalshi_legs.jsonl").exists() and (inp / "input").is_dir():
        inp = inp / "input"
    legs_path = inp / "kalshi_legs.jsonl"
    snap_path = inp / "kalshi_pregame_snapshots.parquet"
    rows = [json.loads(line) for line in legs_path.open() if line.strip()]
    legs = pd.DataFrame(rows)
    legs = legs[(legs["ask"] >= 0.85) & (legs["ask"] <= 0.95)].copy()
    legs["date"] = pd.to_datetime(legs["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    legs["ticker"] = legs["kalshi_ticker"].astype(str)
    legs["game"] = legs["game"].astype(str)
    legs["sport"] = legs["sport"].astype(str)
    legs["side"] = legs["side"].astype(str).str.lower()

    # Get game start times from the supplied snapshot export, then convert UTC
    # to ET before deriving slate dates and time slots.
    import duckdb
    con = duckdb.connect()
    starts = con.execute(
        "SELECT ticker, min(game_start_utc) AS game_start_utc "
        "FROM read_parquet(?) GROUP BY ticker", [str(snap_path)]
    ).fetchdf()
    con.close()
    legs = legs.merge(starts, on="ticker", how="left")
    ts = pd.to_datetime(legs["game_start_utc"], utc=True, errors="coerce")
    et = ts.dt.tz_convert("America/New_York")
    legs["snapshot_slate_date"] = et.dt.strftime("%Y-%m-%d")
    legs["slot"] = (et.dt.hour.fillna(-1).astype(int) * 60 + et.dt.minute.fillna(-1).astype(int)) // 120
    # Use the dated leg export as the primary date, but require agreement when
    # a snapshot match exists; this prevents UTC-date joins.
    legs = legs[(legs["snapshot_slate_date"].isna()) | (legs["snapshot_slate_date"] == legs["date"])].copy()
    legs["slot"] = legs["slot"].fillna(-1).astype(int)
    legs["direction"] = np.where(legs["stat_family"].astype(str).str.upper().str.contains("OVER|TOTAL"), "over", np.where(legs["side"].eq("yes"), "favourite", "other"))
    legs["outcome_hit"] = pd.to_numeric(legs["outcome_hit"], errors="coerce").fillna(0).astype(int)
    legs["ask"] = pd.to_numeric(legs["ask"], errors="coerce")
    legs = legs[legs["date"].between("2025-11-03", "2026-12-26")]

    split = np.where(legs["date"] <= "2026-09-30", "train", np.where(legs["date"] <= "2026-11-30", "test", "holdout"))
    legs["split"] = split
    rng_seed = 20261227 + zlib.crc32(b"FBQ-870")
    tickets = []
    for date, day in legs.groupby("date", sort=True):
        groups = {g: x.sort_values(["ask", "ticker"], ascending=[False, True]).reset_index(drop=True) for g, x in day.groupby("game")}
        for k in (12, 16):
            for idx in range(1000):
                rr = choose_random(groups, k, np.random.default_rng(rng_seed + idx + k * 100000 + zlib.crc32(date.encode())))
                if rr is not None:
                    tickets.append(make_ticket(rr, date, "random", k, idx))
            for construction, fn in (("one_leg_per_game", choose_one_per_game), ("anti_correlation", choose_anti)):
                rr = fn(groups, k)
                if rr is not None:
                    tickets.append(make_ticket(rr, date, construction, k, 0))
    t = pd.DataFrame(tickets)
    if t.empty:
        raise RuntimeError("no tickets constructed")
    t["split"] = np.where(t["date"] <= "2026-09-30", "train", np.where(t["date"] <= "2026-11-30", "test", "holdout"))

    ledger = []
    for construction in ("random", "one_leg_per_game", "anti_correlation"):
        for k in (12, 16):
            for haircut in (1.0, 0.8, 0.6):
                for fee_name, fee_rate in (("taker", 0.07), ("maker_stress", 0.0175)):
                    for split_name, x in t[(t["construction"] == construction) & (t["k"] == k)].groupby("split", sort=False):
                        y = x.copy()
                        p = y["prod_ask"].to_numpy(float) * haircut
                        fee = fee_rate * p * (1.0 - p)
                        cost = p + fee
                        y["roi"] = np.where(y["hit"].to_numpy(int) == 1, 1.0 / cost - 1.0, -1.0)
                        se_d, t_d, n_d = cluster_stats(y, "date")
                        se_g, t_g, n_g = cluster_stats(y, "anchor_game")
                        if np.isfinite(se_d) and np.isfinite(se_g) and se_d >= se_g:
                            cluster, se, stat, n_clusters = "date", se_d, t_d, n_d
                        else:
                            cluster, se, stat, n_clusters = "anchor_game", se_g, t_g, n_g
                        ledger.append({
                            "construction": construction, "k": k, "haircut": haircut,
                            "pricing": fee_name, "split": split_name, "n_tickets": len(y),
                            "n_dates": int(y["date"].nunique()), "n_anchor_games": int(y["anchor_game"].nunique()),
                            "mean_prod_ask": float(y["prod_ask"].mean()), "mean_cost": float(cost.mean()),
                            "ticket_hit_rate": float(y["hit"].mean()), "mean_roi": float(y["roi"].mean()),
                            "cluster": cluster, "se": float(se), "t": float(stat), "p": normal_p(stat),
                            "n_clusters": int(n_clusters),
                        })
    led = pd.DataFrame(ledger)
    pvals = led["p"].to_numpy(float)
    order = np.argsort(pvals)
    q = np.empty(len(pvals), dtype=float)
    q[order] = np.minimum.accumulate((pvals[order] * len(pvals) / np.arange(1, len(pvals) + 1))[::-1])[::-1]
    led["q_bh_global"] = np.clip(q, 0, 1)
    led.to_csv(out / "fbqx870_ledger.csv", index=False)
    meta = {
        "input_rows_after_filter": int(len(legs)), "input_dates": int(legs["date"].nunique()),
        "min_date": str(legs["date"].min()), "max_date": str(legs["date"].max()),
        "snapshot_matches": int(legs["snapshot_slate_date"].notna().sum()),
        "snapshot_date_mismatches_dropped": int((legs["snapshot_slate_date"].notna() & (legs["snapshot_slate_date"] != legs["date"])).sum()),
        "tickets": int(len(t)), "variants": int(len(led)), "random_tickets_per_date": 1000,
    }
    (out / "fbqx870_results.json").write_text(json.dumps({"meta": meta, "ledger": led.to_dict(orient="records")}, indent=2))
    print(json.dumps(meta, sort_keys=True))


if __name__ == "__main__":
    main()
