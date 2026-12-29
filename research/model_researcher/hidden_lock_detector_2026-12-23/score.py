#!/usr/bin/env python3
"""
Forward Preregistration Scorer for M4b: NHL Rested vs Opp B2B (Paper-Only).
Strictly scores game_date_pt >= 2026-12-24 using read-only game_lines.db + quote_time_log.
"""
import glob
import json
import math
import os
import re
import sqlite3
from datetime import datetime, timezone

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
START_DATE = "2026-12-24"
SEED = 20261223
B_BOOT = 2000


def kalshi_fee(ask):
    a = np.clip(ask, 0.0, 1.0)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def norm_name(s):
    if not s:
        return ""
    s = re.sub(r"[^a-z0-9 ]+", "", str(s).lower().strip())
    return re.sub(r"\s+", " ", s).strip()


def cluster_boot_roi(y, ask, clusters, B=B_BOOT, seed=SEED):
    y = np.asarray(y, dtype=np.float64)
    ask = np.asarray(ask, dtype=np.float64)
    fee = kalshi_fee(ask)
    pnl = y - ask - fee
    cost = ask + fee
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    K = int(inv.max()) + 1
    if K < 2:
        r = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else 0.0
        return K, [r, r]
    c_pnl = np.bincount(inv, weights=pnl, minlength=K)
    c_cost = np.bincount(inv, weights=cost, minlength=K)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(np.float64)
    broi = np.where((W @ c_cost) > 0, (W @ c_pnl) / (W @ c_cost), 0.0)
    return K, [round(float(np.percentile(broi, 2.5)), 4), round(float(np.percentile(broi, 97.5)), 4)]


def main():
    conn = sqlite3.connect(f"file:{os.path.join(ROOT, 'data/game_lines.db')}?mode=ro", uri=True)
    evs = pd.read_sql_query(
        """
        SELECT ge.source_event_id, ge.game_date, ge.home, ge.away, gr.home_score, gr.away_score
        FROM game_events ge
        LEFT JOIN game_results gr ON ge.event_key = gr.event_key
        WHERE ge.sport = 'NHL' AND ge.game_date >= '2026-12-01'
        ORDER BY ge.game_date
        """,
        conn,
    )
    conn.close()

    last_played = {}
    info = {}
    for r in evs.itertuples(index=False):
        gd = datetime.strptime(str(r.game_date)[:10], "%Y-%m-%d").date()
        hr = (gd - last_played[r.home]).days - 1 if r.home in last_played else None
        ar = (gd - last_played[r.away]).days - 1 if r.away in last_played else None
        if r.source_event_id and pd.notna(r.home_score) and pd.notna(r.away_score):
            info[str(r.source_event_id)] = {
                "date": str(r.game_date)[:10],
                "home": r.home, "away": r.away,
                "hr": hr, "ar": ar,
                "hs": float(r.home_score), "as": float(r.away_score),
            }
        last_played[r.home] = gd
        last_played[r.away] = gd

    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_2026122[4-9]*.parquet")))
    snaps += sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_2026123*.parquet")))
    snaps += sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_2027*.parquet")))

    cols = ["snapshot_ts_utc", "sport", "market_type", "ticker", "yes_sub_title", "line", "game_id", "game_date_pt", "pregame", "side", "ask", "ask_valid"]
    parts = []
    for p in snaps:
        try:
            d = pd.read_parquet(p, columns=cols)
            d = d[(d["sport"].str.upper() == "NHL") & (d["market_type"].isin(["moneyline", "spread"])) & (d["pregame"] == True) & (d["ask_valid"] == True) & (d["game_date_pt"].astype(str) >= START_DATE)]
            if len(d):
                parts.append(d)
        except Exception:
            continue

    if not parts:
        print(json.dumps({"status": "NO_FORWARD_DATA_YET", "start_date": START_DATE}, indent=2))
        return

    df = pd.concat(parts, ignore_index=True).sort_values("snapshot_ts_utc").drop_duplicates(subset=["ticker", "side"], keep="last")
    rows = []
    for r in df.itertuples(index=False):
        gid = str(r.game_id).replace(".0", "")
        g = info.get(gid)
        if not g or g["hr"] is None or g["ar"] is None:
            continue
        st, h, a = norm_name(r.yes_sub_title), norm_name(g["home"]), norm_name(g["away"])
        if st and (st in h or h in st) and not (st in a or a in st):
            tside = "home"
        elif st and (st in a or a in st) and not (st in h or h in st):
            tside = "away"
        else:
            continue
        side = str(r.side).lower()
        bet_home = (tside == "home" and side == "yes") or (tside == "away" and side == "no")
        tr = g["hr"] if bet_home else g["ar"]
        orr = g["ar"] if bet_home else g["hr"]
        if not (orr == 0 and tr >= 1):
            continue
        margin = (g["hs"] - g["as"]) if tside == "home" else (g["as"] - g["hs"])
        if r.market_type == "moneyline":
            if margin == 0:
                continue
            yes_win = margin > 0
        else:
            if pd.isna(r.line) or abs(margin - abs(float(r.line))) < 1e-9:
                continue
            yes_win = margin > abs(float(r.line))
        y = int(yes_win if side == "yes" else (not yes_win))
        rows.append({"game_id": gid, "date": g["date"], "ask": float(r.ask), "y": y})

    out = {"generated_utc": datetime.now(timezone.utc).isoformat(), "start_date": START_DATE, "bands": {}}
    res_df = pd.DataFrame(rows)
    for bname, (lo, hi) in [("0.30_0.70", (0.30, 0.70)), ("0.35_0.65", (0.35, 0.65))]:
        sub = res_df[(res_df["ask"] >= lo) & (res_df["ask"] <= hi)] if len(res_df) else res_df
        if len(sub) == 0:
            out["bands"][bname] = {"n": 0}
            continue
        y = sub["y"].to_numpy(dtype=np.float64)
        ask = sub["ask"].to_numpy(dtype=np.float64)
        fee = kalshi_fee(ask)
        roi = float((y - ask - fee).sum() / (ask + fee).sum())
        ng, gci = cluster_boot_roi(y, ask, sub["game_id"], seed=SEED)
        nd, dci = cluster_boot_roi(y, ask, sub["date"], seed=SEED + 1)
        out["bands"][bname] = {
            "n": int(len(sub)), "n_games": ng, "n_dates": nd,
            "hit": round(float(y.mean()), 4), "mean_ask": round(float(ask.mean()), 4),
            "roi_on_cost": round(roi, 4), "game_roi_ci95": gci, "date_roi_ci95": dci,
        }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
