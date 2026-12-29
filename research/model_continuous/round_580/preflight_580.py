#!/usr/bin/env python3
"""Round 580 metadata-only preflight: 2026-27 sharp bookmaker tape alternate
PLAYER-prop rungs (player_*_alternate markets, close snapshot). No outcome join,
no fit, no outcome-conditioned statistic. Writes preflight_580.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"

SPORTS = ["nba", "nfl", "nhl"]


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def main():
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "player", "point", "price"]
    s = pq.read_table(TAPE, columns=cols).to_pandas()
    alt = s[s.sport.isin(SPORTS) & s.market.str.endswith("_alternate") & ~s.market.isin(
        ["alternate_spreads", "alternate_totals"])].copy()
    assert (alt.outcome == "Over").all()
    meta = {"tape": str(TAPE), "raw_rows": int(len(alt))}
    meta["rows_by_sport_market"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in alt.groupby(["sport", "market"]).size().items()
    }
    meta["events_by_sport"] = {k: int(v) for k, v in alt.groupby("sport")["event_id"].nunique().items()}
    meta["events_by_market"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in alt.groupby(["sport", "market"])["event_id"].nunique().items()
    }
    meta["players_by_market"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in alt.groupby(["sport", "market"])["player"].nunique().items()
    }
    meta["books_by_sport"] = {k: int(v) for k, v in alt.groupby("sport")["bookmaker"].nunique().items()}
    meta["kinds_by_sport"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in alt.groupby(["sport", "kind"]).size().items()
    }
    alt["pt_date"] = (pd.to_datetime(alt["commence_time"], utc=True)
                      .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))
    meta["events_by_sport_pt_date"] = {
        f"{sp}|{d}": int(v) for (sp, d), v in alt.groupby(["sport", "pt_date"])["event_id"].nunique().items()
    }
    # duplicates
    dup = alt.duplicated(["event_id", "player", "market", "point", "bookmaker"]).sum()
    meta["duplicate_event_player_market_point_book_rows"] = int(dup)
    # point values
    meta["point_all_half_integer"] = bool(np.allclose(alt["point"].dropna() % 1.0, 0.5))
    meta["point_missing_rows"] = int(alt["point"].isna().sum())
    meta["point_by_sport_market"] = {
        f"{k[0]}:{k[1]}": {"min": float(g.min()), "max": float(g.max()), "nunique": int(g.nunique())}
        for k, g in alt.groupby(["sport", "market"])["point"]
    }
    meta["price_nonfinite_or_bad_rows"] = int((~np.isfinite(alt["price"]) | (alt["price"] == 0)).sum())
    meta["player_missing_rows"] = int(alt["player"].isna().sum())
    alt["imp"] = imp(alt["price"])
    alt = alt[np.isfinite(alt["imp"]) & (alt["imp"] > 0) & (alt["imp"] < 1)].copy()

    # per-book quote: median implied probability across duplicate rows for the same
    # (event, player, market, point, bookmaker) (pre-registered de-duplication rule)
    bk_keys = ["sport", "event_id", "pt_date", "home_team", "away_team", "player", "market", "point", "bookmaker"]
    bookq = alt.groupby(bk_keys, sort=True).agg(imp_book=("imp", "median"), n_rows=("imp", "size")).reset_index()
    meta["per_book_quotes"] = int(len(bookq))
    meta["book_dup_groups"] = int((bookq["n_rows"] > 1).sum())
    meta["book_dup_rows_extra"] = int((bookq["n_rows"] - 1).sum())
    # consensus rows: median across books of per-book implied Over prob
    keys = ["sport", "event_id", "pt_date", "home_team", "away_team", "player", "market", "point"]
    agg = bookq.groupby(keys, sort=True).agg(
        p_raw=("imp_book", "median"), nbooks=("imp_book", "size"),
        p_min=("imp_book", "min"), p_max=("imp_book", "max"),
    ).reset_index()
    n2 = bookq.groupby(keys, sort=True)["imp_book"].std(ddof=1).rename("disp").reset_index()
    agg = agg.merge(n2, on=keys, how="left")
    meta["consensus_rows"] = int(len(agg))
    meta["consensus_rows_by_sport_market"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in agg.groupby(["sport", "market"]).size().items()
    }
    meta["consensus_players_by_sport_market"] = {
        f"{k[0]}:{k[1]}": int(v) for k, v in agg.groupby(["sport", "market"])["player"].nunique().items()
    }
    meta["nbooks_distribution"] = {str(k): int(v) for k, v in agg["nbooks"].value_counts().sort_index().items()}
    meta["rungs_per_event"] = {
        sp: {"events": int(g["event_id"].nunique()), "rungs": int(len(g)),
             "mean_rungs_per_event": float(len(g) / g["event_id"].nunique())}
        for sp, g in agg.groupby("sport")
    }
    # ladder length per (event, player, market)
    lad = agg.groupby(["event_id", "player", "market"])["point"].nunique().rename("ladder_len").reset_index()
    agg = agg.merge(lad, on=["event_id", "player", "market"], how="left")
    meta["ladders_total"] = int(len(lad))
    meta["ladder_len_distribution"] = {str(k): int(v) for k, v in lad["ladder_len"].value_counts().sort_index().items()}
    meta["factor_distributions"] = {
        "p_raw": {"n": int(len(agg)), "mean": float(agg["p_raw"].mean()), "sd": float(agg["p_raw"].std()),
                  "min": float(agg["p_raw"].min()), "max": float(agg["p_raw"].max())},
        "logit_p": {"n": int(len(agg)),
                    "mean": float(np.log(agg["p_raw"] / (1 - agg["p_raw"])).mean()),
                    "sd": float(np.log(agg["p_raw"] / (1 - agg["p_raw"])).std()),
                    "min": float(np.log(agg["p_raw"] / (1 - agg["p_raw"])).min()),
                    "max": float(np.log(agg["p_raw"] / (1 - agg["p_raw"])).max())},
        "logit_sq": {"n": int(len(agg)),
                     "mean": float((np.log(agg["p_raw"] / (1 - agg["p_raw"])) ** 2).mean()),
                     "sd": float((np.log(agg["p_raw"] / (1 - agg["p_raw"])) ** 2).std())},
        "disp": {
            "n": int(agg["disp"].notna().sum()), "mean": float(agg["disp"].mean()),
            "sd": float(agg["disp"].std()), "median": float(agg["disp"].median()),
            "min": float(agg["disp"].min()), "max": float(agg["disp"].max())},
        "nbooks": {"n": int(len(agg)), "mean": float(agg["nbooks"].mean()), "sd": float(agg["nbooks"].std()),
                   "min": float(agg["nbooks"].min()), "max": float(agg["nbooks"].max())},
        "ladder_len": {"n": int(len(agg)), "mean": float(agg["ladder_len"].mean()),
                       "sd": float(agg["ladder_len"].std()), "min": float(agg["ladder_len"].min()),
                       "max": float(agg["ladder_len"].max())},
    }
    meta["rows_with_nbooks_ge_2"] = int((agg["nbooks"] >= 2).sum())
    meta["pt_date_range_by_sport"] = {
        sp: [str(g["pt_date"].min()), str(g["pt_date"].max())] for sp, g in agg.groupby("sport")
    }
    (ROUND / "preflight_580.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
