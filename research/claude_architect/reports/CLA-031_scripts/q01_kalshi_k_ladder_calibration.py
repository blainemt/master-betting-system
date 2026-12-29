"""CLA-031 q01 (ticket T01): full-ladder calibration of Kalshi KXMLBKS pre-game quotes, 2026.

STATUS: DRAFT. Written by Claude Architect; NEVER EXECUTED (python was not runnable in the
authoring session). Freebuff must run, debug and verify before any number is quoted.

Why: FBQ-529 scored one arbitrary rung per pitcher-game (see CLA-031 report section 2.1).
This script needs no model. It asks: are the ladder's side prices calibrated, by price bucket and
side, net of the exact fee? It also audits the 429 "DNP/unmatched" rows FBQ-529 dropped.

Read-only. Inputs are cached parquet files only. No SQLite, no network, no writes.
Run from repo root:  python3 research/claude_architect/reports/CLA-031_scripts/q01_kalshi_k_ladder_calibration.py
"""
import math
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path("research/freebuff_runs/fbq529_work")
TAKER = 0.07
SPREAD_MAX = 0.05
B_BOOT = 2000
SEED = 31
BUCKETS = [0.02, 0.05, 0.10, 0.20, 0.35, 0.65, 0.80, 0.90, 0.95, 0.98, 1.00]


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s.lower())
    return re.sub(r"[^a-z]", "", s)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    mid = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((mid - half) / den, (mid + half) / den)


def fee_c1(a):
    """Exact taker fee for a ONE-contract order (ceil to the cent)."""
    return np.ceil(TAKER * a * (1 - a) * 100 - 1e-12) / 100


def fee_smooth(a):
    """Per-contract fee as order size grows (rounding amortised)."""
    return TAKER * a * (1 - a)


def boot_ci(df, cluster, num_cols, den_col, B=B_BOOT):
    """Cluster bootstrap CI for (sum(num_cols[0]) - sum(num_cols[1])) / sum(den_col).

    Works on per-cluster sums, so it is fast. den_col="n" means divide by the row count.
    """
    g = df.assign(n=1.0).groupby(cluster)
    a = np.column_stack([g[num_cols[0]].sum().to_numpy(), g[num_cols[1]].sum().to_numpy(),
                         g[den_col].sum().to_numpy()])
    if len(a) < 10:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(a), size=(B, len(a)))
    s = a[idx].sum(axis=1)                      # shape (B, 3)
    stat = (s[:, 0] - s[:, 1]) / s[:, 2]
    return tuple(np.nanpercentile(stat, [2.5, 97.5]))


def main():
    q = pd.read_parquet(WORK / "kalshi_k_quotes.parquet")
    print("columns:", list(q.columns))
    print("raw rows:", len(q))
    q = q[q["game_pk"].notna()].copy()
    q["game_pk"] = q["game_pk"].astype("int64")
    q["result"] = q["result"].astype(str).str.lower()
    # Added in the second pass (unrun): void/scalar rows show how scratched pitchers settle.
    print("result values before the yes/no filter:")
    print(q["result"].value_counts(dropna=False).to_string())
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["k_line"] = pd.to_numeric(q["ticker"].str.rsplit("-", n=1).str[-1], errors="coerce")
    q = q[q["k_line"].notna()].copy()
    q["pname"] = q["title"].str.split(":").str[0].map(nrm)
    q["pg"] = q["game_pk"].astype(str) + "|" + q["pname"]
    q["slate_date"] = (pd.to_datetime(q["tip_ts"], unit="s", utc=True)
                       .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))

    # --- DNP / unmatched audit (FBQ-529 dropped these without reporting how they resolved) ---
    box = pd.read_parquet(WORK / "box_starters_2026.parquet")
    box = box[pd.to_numeric(box["gamesStarted"], errors="coerce").fillna(0) >= 1].copy()
    box["pname"] = box["name"].map(nrm)
    box["y_k"] = pd.to_numeric(box["strikeOuts"], errors="coerce")
    q = q.merge(box[["game_pk", "pname", "y_k"]].drop_duplicates(["game_pk", "pname"]),
                on=["game_pk", "pname"], how="left")
    q["matched"] = q["y_k"].notna()
    um = q[~q["matched"]]
    print("\n## Unmatched (listed pitcher has no start in box) rows:", len(um),
          "| pitcher-games:", um["pg"].nunique())
    if len(um):
        print(um.groupby("result").size().to_string())
        print("share resolved YES by k_line:")
        print(um.assign(y=(um["result"] == "yes").astype(int)).groupby("k_line")["y"]
              .agg(["size", "mean"]).to_string())
        print("sample:", um[["ticker", "title", "result"]].head(15).to_string())

    # --- quote filters identical to FBQ-529 ---
    m = q[q["matched"] & q["yes_ask_pre"].notna() & q["yes_bid_pre"].notna()].copy()
    m["spread"] = m["yes_ask_pre"] - m["yes_bid_pre"]
    wide = m[m["spread"] > SPREAD_MAX + 1e-9]
    print("\nrows with spread > 5c (excluded from taker tables):", len(wide), "of", len(m))
    m = m[(m["spread"] >= -1e-9) & (m["spread"] <= SPREAD_MAX + 1e-9)
          & (m["yes_bid_pre"] > 0) & (m["yes_ask_pre"] < 1)].copy()
    print("markets after filters:", len(m), "| pitcher-games:", m["pg"].nunique(),
          "| dates:", m["slate_date"].nunique())
    print("rungs per pitcher-game:", m.groupby("pg").size().describe().round(2).to_dict())

    sides = []
    for side in ("yes", "no"):
        z = m.copy()
        z["side"] = side
        if side == "yes":
            z["ask"] = z["yes_ask_pre"]
            z["mid"] = 0.5 * (z["yes_bid_pre"] + z["yes_ask_pre"])
            z["y"] = (z["result"] == "yes").astype(int)
        else:
            z["ask"] = 1 - z["yes_bid_pre"]
            z["mid"] = 1 - 0.5 * (z["yes_bid_pre"] + z["yes_ask_pre"])
            z["y"] = (z["result"] == "no").astype(int)
        sides.append(z)
    s = pd.concat(sides, ignore_index=True)
    s["cost_c1"] = s["ask"] + fee_c1(s["ask"])
    s["cost_sm"] = s["ask"] + fee_smooth(s["ask"])
    s["bucket"] = pd.cut(s["ask"], BUCKETS, right=False)

    def roi(col):
        return lambda d: (d["y"].sum() - d[col].sum()) / d[col].sum()

    print("\n## Calibration by side x ask bucket (all rungs; nested rungs are NOT independent)")
    print("| side | bucket | n | pitcher-games | dates | mean ask | mean mid | hit | hit-mid "
          "| hit-mid 95% CI (date clusters) | ROI C=1 | ROI large-C | ROI large-C 95% CI (date) |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|")
    for (side, b), d in s.groupby(["side", "bucket"], observed=True):
        if len(d) < 50:
            continue
        gap = lambda x: x["y"].mean() - x["mid"].mean()
        lo, hi = boot_ci(d, "slate_date", ("y", "mid"), "n")
        rlo, rhi = boot_ci(d, "slate_date", ("y", "cost_sm"), "cost_sm")
        print(f"| {side} | {b} | {len(d)} | {d['pg'].nunique()} | {d['slate_date'].nunique()} "
              f"| {d['ask'].mean():.4f} | {d['mid'].mean():.4f} | {d['y'].mean():.4f} "
              f"| {gap(d):+.4f} | [{lo:+.4f}, {hi:+.4f}] | {roi('cost_c1')(d):+.4f} "
              f"| {roi('cost_sm')(d):+.4f} | [{rlo:+.4f}, {rhi:+.4f}] |")

    # --- certification view: ONE leg per pitcher-game per bucket (independent clusters) ---
    print("\n## Lock buckets, one leg per pitcher-game (leg nearest the bucket midpoint)")
    print("| side | bucket | n legs | hit | Wilson 95% | mean ask | mean cost large-C | hit - cost |")
    print("|---|---|---:|---:|---|---:|---:|---:|")
    for lo_b, hi_b in [(0.80, 0.90), (0.90, 0.95), (0.95, 0.98), (0.98, 1.00)]:
        for side in ("yes", "no"):
            d = s[(s["side"] == side) & (s["ask"] >= lo_b) & (s["ask"] < hi_b)].copy()
            if d.empty:
                continue
            d["dist"] = (d["ask"] - 0.5 * (lo_b + hi_b)).abs()
            d = d.sort_values("dist").drop_duplicates("pg")
            w = wilson(int(d["y"].sum()), len(d))
            print(f"| {side} | [{lo_b},{hi_b}) | {len(d)} | {d['y'].mean():.4f} "
                  f"| [{w[0]:.4f}, {w[1]:.4f}] | {d['ask'].mean():.4f} "
                  f"| {d['cost_sm'].mean():.4f} | {d['y'].mean() - d['cost_sm'].mean():+.4f} |")

    # --- stability by month, and T-6h vs T-15m drift (closing-line-value proxy) ---
    s["month"] = s["slate_date"].str[:7]
    lock = s[s["ask"] >= 0.90]
    print("\n## Lock sides (ask >= 0.90) by month")
    print(lock.groupby(["side", "month"]).agg(n=("y", "size"), ask=("ask", "mean"),
                                               hit=("y", "mean")).round(4).to_string())
    if "yes_ask_6h" in m.columns:
        d = m[m["yes_ask_6h"].notna()]
        print("\n## YES ask drift T-6h -> pre-tip: n", len(d),
              "mean", round(float((d["yes_ask_pre"] - d["yes_ask_6h"]).mean()), 4),
              "mean abs", round(float((d["yes_ask_pre"] - d["yes_ask_6h"]).abs().mean()), 4))


if __name__ == "__main__":
    main()
