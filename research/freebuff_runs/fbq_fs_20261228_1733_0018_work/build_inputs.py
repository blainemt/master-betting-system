#!/usr/bin/env python3
"""Build compact read-only inputs for FBQ-FS-20261228-1733-0018 (ml_feature_models).
Local lightweight pass only: selects columns, derives ET dates/markets, writes parquet
inside this study work dir. No SQLite opened, no bets, no live model edits.
"""
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq_fs_20261228_1733_0018_work"
IN = WORK / "input"
CUTOFF = "2026-12-26"


def norm_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def hockey_key(s):
    p = norm_key(s).split()
    return "" if not p else p[-1] + "|" + (p[0][0] if p[0] else "")


def main():
    IN.mkdir(parents=True, exist_ok=True)

    # ---------------- F3 Dec-2026 real-Kalshi compact panel ----------------
    f3 = pd.read_parquet(HERE / "fbq880_work" / "f3_panel.parquet")
    f3["slate_date"] = f3["slate_date"].astype(str)
    f3 = f3[f3["slate_date"] <= CUTOFF].copy()
    for c in ["bid", "ask", "mid", "line", "model_p", "model_p_raw", "minutes_to_tip",
              "volume", "open_interest", "proj_minutes", "main_line_rank", "spread"]:
        if c in f3.columns:
            f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3["spread"] = (f3["ask"] - f3["bid"]).clip(lower=0).round(4)
    keep_cols = ["sport", "series", "market_type", "ticker", "game_key", "game_id", "player",
                 "player_n", "team", "line", "strike_type", "slate_date", "game_start_utc",
                 "snapshot_ts_utc", "minutes_to_tip", "bid", "ask", "mid", "spread", "model_p",
                 "model_p_raw", "main_line_rank", "proj_minutes", "injury_status", "volume",
                 "open_interest", "side", "result", "hit", "yes_sub_title", "kalshi_title"]
    f3 = f3[[c for c in keep_cols if c in f3.columns]].copy()
    f3.to_parquet(IN / "f3_compact.parquet", index=False)
    print("f3_compact", f3.shape, "dates", f3.slate_date.nunique(),
          f3.slate_date.min(), f3.slate_date.max(),
          "tickers", f3.ticker.nunique(), flush=True)

    # ---------------- F3 box scores (Nov-Dec 2026, <= cutoff) ----------------
    b19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
    nba_box = pd.read_parquet(b19 / "nba_box_player_games.parquet")
    nba_box["date"] = nba_box["date"].astype(str)
    nba_box = nba_box[nba_box["date"] <= CUTOFF].copy()
    nba_box["key"] = nba_box["player"].map(norm_key)
    nba_box = nba_box[["game_id", "date", "team", "pid", "player", "key", "starter", "dnp",
                       "minutes", "pts", "reb", "ast", "tpm", "stl", "blk", "margin"]].copy()
    nba_box.to_parquet(IN / "f3_box_nba.parquet", index=False)
    print("f3_box_nba", nba_box.shape, nba_box.date.min(), nba_box.date.max(), flush=True)

    nhl_box = pd.read_parquet(b19 / "nhl_box_player_games.parquet")
    nhl_box["date"] = nhl_box["date"].astype(str)
    nhl_box = nhl_box[nhl_box["date"] <= CUTOFF].copy()
    nhl_box["key"] = nhl_box["player"].map(hockey_key)
    nhl_box = nhl_box[["game_id", "date", "team", "pid", "player", "key", "position",
                       "minutes", "goals", "ast", "pts", "sog"]].copy()
    nhl_box.to_parquet(IN / "f3_box_nhl.parquet", index=False)
    print("f3_box_nhl", nhl_box.shape, nhl_box.date.min(), nhl_box.date.max(), flush=True)

    # ---------------- Historical NBA contracts + box ----------------
    pc = ROOT / "data" / "projection_cache"
    parts = []
    stat_map = {
        "nba_assists_scored.pkl": ("player_assists", "ast"),
        "nba_points_scored.pkl": ("player_points", "pts"),
        "nba_rebounds_scored.pkl": ("player_rebounds", "reb"),
        "nba_threes_scored.pkl": ("player_threes", "tpm"),
    }
    for fn, (market, stat) in stat_map.items():
        d = pd.read_pickle(pc / fn)
        cols = ["market", "player", "line", "gid", "pid", "actual", "y", "books", "market_p",
                "over_decimal", "under_decimal", "modal", "date"]
        x = d[cols].copy()
        x["market"] = market
        x["stat"] = stat
        x["date"] = x["date"].astype(str).str[:10]
        x["gid"] = x["gid"].astype(str)
        x["pid"] = x["pid"].astype(str)
        for c in ["line", "actual", "y", "books", "market_p", "over_decimal", "under_decimal"]:
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x["overround"] = 1.0 / x["over_decimal"] + 1.0 / x["under_decimal"]
        dt = pd.to_datetime(x["date"], errors="coerce")
        x["season"] = (dt.dt.year.where(dt.dt.month >= 10, dt.dt.year - 1)).astype("Int64")
        x["season_label"] = x["season"].astype(str) + "-" + (x["season"] + 1).astype(str).str[-2:]
        x = x[x["date"] <= CUTOFF].copy()
        x = x[(x["books"] >= 2) & (x["overround"] > 1.02) & (x["overround"] < 1.35)].copy()
        parts.append(x)
        print("  hist nba", market, len(x), flush=True)
        del d, x
    hna = pd.concat(parts, ignore_index=True)
    hna = hna[["market", "stat", "season", "season_label", "date", "gid", "pid", "player",
               "line", "modal", "actual", "y", "books", "market_p", "over_decimal",
               "under_decimal", "overround"]].copy()
    hna.to_parquet(IN / "hist_nba_contracts.parquet", index=False)
    print("hist_nba_contracts", hna.shape, hna.date.min(), hna.date.max(),
          hna.season_label.value_counts().to_dict(), "y mean", float(hna.y.mean()), flush=True)

    hbox = pd.read_parquet(HERE / "scout002_work" / "box_pg.parquet")
    hbox = hbox[hbox["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"])].copy()
    hbox = hbox[["gid", "date_et", "season", "team", "opp", "pid", "posg", "height", "played",
                 "starter", "min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "pf"]].copy()
    hbox["gid"] = hbox["gid"].astype(str)
    hbox["pid"] = hbox["pid"].astype(str)
    hbox["date_et"] = hbox["date_et"].astype(str)
    hbox = hbox[hbox["date_et"] <= CUTOFF].copy()
    hbox.to_parquet(IN / "hist_nba_box.parquet", index=False)
    print("hist_nba_box", hbox.shape, hbox.date_et.min(), hbox.date_et.max(), flush=True)

    # ---------------- Historical NHL contracts ----------------
    nhl = pd.read_pickle(pc / "nhl_contracts.pkl")
    cols = ["market", "player", "line", "gid", "pid", "date", "actual", "y", "books",
            "market_p", "over_decimal", "under_decimal", "modal"]
    nhl = nhl[cols].copy()
    nhl["date"] = nhl["date"].astype(str).str[:10]
    nhl["gid"] = nhl["gid"].astype(str)
    nhl["pid"] = nhl["pid"].astype(str)
    for c in ["line", "actual", "y", "books", "market_p", "over_decimal", "under_decimal"]:
        nhl[c] = pd.to_numeric(nhl[c], errors="coerce")
    nhl["overround"] = 1.0 / nhl["over_decimal"] + 1.0 / nhl["under_decimal"]
    dt = pd.to_datetime(nhl["date"], errors="coerce")
    nhl["season"] = (dt.dt.year.where(dt.dt.month >= 8, dt.dt.year - 1)).astype("Int64")
    nhl["season_label"] = nhl["season"].astype(str) + "-" + (nhl["season"] + 1).astype(str).str[-2:]
    nhl["stat"] = np.where(nhl["market"] == "player_points", "pts", "sog")
    nhl = nhl[nhl["date"] <= CUTOFF].copy()
    nhl = nhl[(nhl["books"] >= 2) & (nhl["overround"] > 1.02) & (nhl["overround"] < 1.35)].copy()
    nhl = nhl[["market", "stat", "season", "season_label", "date", "gid", "pid", "player",
               "line", "modal", "actual", "y", "books", "market_p", "over_decimal",
               "under_decimal", "overround"]].copy()
    nhl.to_parquet(IN / "hist_nhl_contracts.parquet", index=False)
    print("hist_nhl_contracts", nhl.shape, nhl.date.min(), nhl.date.max(),
          nhl.groupby(["season_label", "market"]).size().tail(10).to_dict(),
          "y mean", float(nhl.y.mean()), flush=True)

    summary = {
        "cutoff": CUTOFF,
        "f3_compact": {"rows_side": int(len(f3)), "dates": int(f3.slate_date.nunique()),
                       "date_min": str(f3.slate_date.min()), "date_max": str(f3.slate_date.max()),
                       "tickers": int(f3.ticker.nunique()),
                       "sports": f3.sport.value_counts().to_dict(),
                       "series": f3.series.value_counts().to_dict()},
        "hist_nba_contracts": {"rows": int(len(hna)), "seasons": sorted(hna.season_label.unique().tolist()),
                               "markets": hna.market.value_counts().to_dict()},
        "hist_nhl_contracts": {"rows": int(len(nhl)), "seasons": sorted(nhl.season_label.unique().tolist()),
                               "markets": nhl.market.value_counts().to_dict()},
    }
    (WORK / "build_inputs_summary.json").write_text(json.dumps(summary, indent=2))
    print("done", flush=True)


if __name__ == "__main__":
    main()
