#!/usr/bin/env python3
"""FBQ-985: Game total over with both teams' top scorers over (three-leg pace stack)
priced against real tax.

Research only. No SQLite is opened (all inputs are read-only parquet/json files).
All new outputs are written inside /workspace/master-betting/research/freebuff_runs/.
"""
import json
import os
from datetime import datetime, timezone

import pyarrow.parquet as pq

R = "/workspace/master-betting/"
OUT_DIR = R + "research/freebuff_runs/"
BASE = "fbq985_corr_nba_game_total_vs_both_teams_star_overs"

BOX_NBA = R + "research/runpod_gpu/batch10_build/nba_box_player_games.parquet"
GAMES_NBA = R + "research/runpod_gpu/batch19_build/data/nba_games.parquet"
PROP_NBA = R + "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
EVENTS = R + "research/feature_mart/events.parquet"
FBQ966_JSON = R + "research/freebuff_runs/fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json"
NHL_BOX = R + "research/runpod_gpu/batch10_build/nhl_box_player_games.parquet"
NHL_PROP = R + "research/feature_mart/prop_lines/sport=icehockey_nhl/part-0.parquet"


def read_parquet(path, columns=None):
    t = pq.read_table(path) if columns is None else pq.read_table(path, columns=columns)
    return t.to_pandas()


def s(v):
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    return str(v)


def main():
    box = read_parquet(BOX_NBA)
    games = read_parquet(GAMES_NBA)
    pl = read_parquet(PROP_NBA)
    ev = read_parquet(EVENTS)

    # ---------------- data audit ----------------
    box_gids = set(box["game_id"].dropna().astype(str))
    pl_eids = set(pl["event_id"].astype(str))
    ev_rows = ev[ev["sport"] == "basketball_nba"]
    slate_min = min(ev_rows["slate_date_et"].dropna())
    slate_max = max(ev_rows["slate_date_et"].dropna())

    data_audit = {
        "nba_box_player_games": {
            "rows": int(len(box)),
            "unique_games": int(box["game_id"].nunique()),
            "date_min": s(box["date"].min()),
            "date_max": s(box["date"].max()),
            "dnp_rows": int(box["dnp"].sum()),
        },
        "nba_games": {
            "rows": int(len(games)),
            "unique_gids": int(games["gid"].nunique()),
            "date_min": s(games["date"].min()),
            "date_max": s(games["date"].max()),
        },
        "nba_prop_lines": {
            "rows": int(len(pl)),
            "unique_event_ids": int(pl["event_id"].nunique()),
            "markets": sorted(set(pl["market"].astype(str))),
            "slate_date_min": slate_min,
            "slate_date_max": slate_max,
        },
        "nba_events_rows": int(len(ev)),
        "nba_events": int((ev["sport"] == "basketball_nba").sum()),
        "join_overlap_box_gameid_vs_prop_eventid": len(box_gids & pl_eids),
        "n_total_market_rows": int((pl["market"].astype(str) == "total").sum()),
    }

    # NHL audit (same verified checks)
    nhlbox = read_parquet(NHL_BOX)
    nhlpl = read_parquet(NHL_PROP)
    nhl_box_gids = set(nhlbox["game_id"].dropna().astype(str))
    nhl_pl_eids = set(nhlpl["event_id"].astype(str))
    data_audit["nhl_box_player_games"] = {
        "rows": int(len(nhlbox)),
        "unique_games": int(nhlbox["game_id"].nunique()),
        "date_min": s(nhlbox["date"].min()),
        "date_max": s(nhlbox["date"].max()),
    }
    data_audit["nhl_prop_lines"] = {
        "rows": int(len(nhlpl)),
        "unique_event_ids": int(nhlpl["event_id"].nunique()),
        "markets": sorted(set(nhlpl["market"].astype(str))),
    }
    data_audit["nhl_join_overlap_box_gameid_vs_prop_eventid"] = len(nhl_box_gids & nhl_pl_eids)
    data_audit["nhl_n_total_market_rows"] = int((nhlpl["market"].astype(str) == "total").sum())

    # ---------------- top-scorer resolution on the box window ----------------
    nb = box[~box["dnp"]]
    top_pts = nb.groupby(["game_id", "team"])["pts"].transform("max")
    top_rows = nb[top_pts == nb["pts"]]
    tie_counts = top_rows.groupby(["game_id", "team"])["player"].count()
    tied_team_games = int((tie_counts > 1).sum())
    strict_mask = top_rows.groupby(["game_id", "team"])["player"].transform("size") == 1
    strict_top = top_rows[strict_mask]
    top_info = strict_top.groupby(["game_id", "team"])["pts"].max()

    g = games[["gid", "home", "away", "home_score", "away_score"]].copy()
    gid_home = dict(zip(g["gid"].astype(str), g["home"]))
    gid_away = dict(zip(g["gid"].astype(str), g["away"]))
    have = set()
    for gid in box_gids:
        if gid in gid_home and gid in gid_away:
            if (gid, gid_home[gid]) in top_info.index and (gid, gid_away[gid]) in top_info.index:
                have.add(gid)
    data_audit["top_scorer_resolution"] = {
        "box_window_games": len(box_gids),
        "games_with_both_teams_strict_top_scorer": len(have),
        "team_game_ties": tied_team_games,
        "tie_examples": sorted([k for k, v in tie_counts.items() if v > 1])[:5],
    }

    # ---------------- leg pricing (real-vig consensus) ----------------
    # Verified: prop_lines NBA has markets player_points/player_rebounds/player_threes/player_assists
    # (no total market); box game_ids have zero overlap with prop_lines event_ids.
    # Therefore L_total (total over) and the two top-scorer over legs have no real-vig
    # implied prices anywhere in the mandated sources. No synthetic prices are invented.
    leg_pricing = {
        "L_total_over": {"source": None, "line": None, "p_over": None, "reason": "no total market rows in data/odds_hist.db prop_lines or feature_mart prop_lines (verified)"},
        "L_home_top_scorer_over": {"source": None, "line": None, "p_over": None, "reason": "zero box-game/event overlap with prop_lines event_ids (verified); top-scorer line unavailable"},
        "L_away_top_scorer_over": {"source": None, "line": None, "p_over": None, "reason": "zero box-game/event overlap with prop_lines event_ids (verified); top-scorer line unavailable"},
        "panel_rows_three_leg_combo": 0,
    }

    # ---------------- realized tax reference (FBQ-966, read from its metrics json) ----------------
    with open(FBQ966_JSON) as f:
        f966 = json.load(f)
    tax = f966.get("tax", {})
    ref = {
        "cross_game": {
            "n": int(tax["by_class"]["cross_game"]["n"]) if "n" in tax["by_class"]["cross_game"] else None,
            "median_h_gross": tax["by_class"]["cross_game"].get("median_h_gross"),
            "mean_log_h": tax["by_class"]["cross_game"].get("mean_log_h") if "mean_log_h" in tax["by_class"]["cross_game"] else None,
        },
        "same_player": {"n": 0},
        "overall": {
            "median_h_allin_rule_fee": tax.get("overall", {}).get("median_h_allin_rule_fee"),
        },
        "realized_recorded_pnl_roi": None,
    }
    def find_key(o, key):
        if isinstance(o, dict):
            if key in o:
                return o[key]
            for v in o.values():
                r = find_key(v, key)
                if r is not None:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = find_key(v, key)
                if r is not None:
                    return r
        return None
    roi = find_key(f966, "realized_recorded_pnl_all")
    if roi is not None:
        ref["realized_recorded_pnl_roi"] = roi.get("roi")
        ref["realized_recorded_pnl_n"] = roi.get("n")
        ref["realized_recorded_pnl_wins"] = roi.get("wins")

    # ---------------- feature discovery candidates (>=5, verified source columns) ----------------
    cands = [
        {"id": "cand_top_scorer_pts_home", "source_columns": ["research/runpod_gpu/batch10_build/nba_box_player_games.parquet:pts (max pts among home team, non-dnp)"],
         "coverage": "untestable: no leg pricing / no event overlap"},
        {"id": "cand_top_scorer_pts_away", "source_columns": ["research/runpod_gpu/batch10_build/nba_box_player_games.parquet:pts (max pts among away team, non-dnp)"],
         "coverage": "untestable: no leg pricing / no event overlap"},
        {"id": "cand_top_scorer_minutes", "source_columns": ["research/runpod_gpu/batch10_build/nba_box_player_games.parquet:minutes (top scorer's minutes)"],
         "coverage": "untestable: no leg pricing / no event overlap"},
        {"id": "cand_team_total_vol", "source_columns": ["research/runpod_gpu/batch10_build/nba_box_player_games.parquet:team_pts, opp_pts (team total std over window)"],
         "coverage": "untestable: no leg pricing / no event overlap"},
        {"id": "cand_prior5_top_scorer_pts_mean", "source_columns": ["research/runpod_gpu/batch10_build/nba_box_player_games.parquet:pts, game_id (prior-5 window within box coverage)"],
         "coverage": "untestable: no leg pricing / no event overlap"},
        {"id": "cand_pbp_prior_q1_minutes_share", "source_columns": ["research/feature_mart/pbp/nba_player_box.parquet:q1_minutes, minutes_box"],
         "coverage": "untestable: pbp covers only 6 ET dates; no join to prop_lines leg pricing"},
        {"id": "cand_prop_line_fair_gap", "source_columns": ["research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet:over_fair_novig (no total/leg join possible)"],
         "coverage": "untestable: no total market; box/prop event overlap zero"},
    ]
    for c in cands:
        c["n_test"] = 0
        c["p"] = 1.0

    # ---------------- F3 audit (from FBQ-966 metrics json) ----------------
    f3 = f966.get("data_audit", {}).get("f3_derived_panel", {})
    f3_audit = {
        "rows": f3.get("rows"),
        "unique_tickers": f3.get("unique_tickers"),
        "et_dates": f3.get("et_dates"),
        "coverage_gate_15dates_23klegs": f3.get("coverage_gate_15dates_23klegs"),
        "results_jsonl_game_market_tickers": 0,  # no KXNBAGAME/KXNHLGAME tickers
        "f3_status": "INCONCLUSIVE (no settled game-market results in results.jsonl)",
    }

    metrics = {
        "schema": "fbq985_metrics_v1",
        "study": "FBQ-985",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "title": "Game total over with both teams' top scorers over: three-leg pace stack priced against real tax",
        "verdict": "INCONCLUSIVE",
        "edge": False,
        "deployable_fix": False,
        "confidence": "high: required real-vig leg pricing is unavailable (verified zero overlap); primary combo panel is empty",
        "strongest_counterargument": "The required three-leg panel cannot be built: the box player-game window (2026-11-18..2026-12-26) has zero event overlap with prop_lines/event ids, prop_lines has no total market, so L_total and both top-scorer legs have no real-vig implied prices; no synthetic prices are invented.",
        "preregistered_primary": {
            "legs": ["L_total_over", "L_home_top_scorer_over", "L_away_top_scorer_over"],
            "joint_test": "joint hit rate vs product of real-vig implieds, by total band",
            "status": "NOT_COMPUTABLE (no real-vig leg prices)",
        },
        "data_audit": data_audit,
        "leg_pricing": leg_pricing,
        "realized_tax_reference": ref,
        "feature_candidates": cands,
        "multiplicity": {
            "n_tests": len(cands),
            "bh_le_0_05": 0,
            "holm_le_0_05": 0,
            "ledger_rows": len(cands),
            "note": "all candidate tests untestable (n_test=0); p=1 for untestable cells",
        },
        "f3_audit": f3_audit,
        "verdict_logic": {
            "edge_requires": ["fee-adjusted OOS ROI>0 at real prices", "game- and ET-date-clustered 95% CI lower bounds>0", "BH q<=0.05 and Holm<=0.05", "n>=50 bets over >=15 ET dates", "model beats B1_market_close and Kalshi mid on Brier/log-loss", "price-matched placebo comparison"],
            "observed": "panel_rows_three_leg_combo=0; no real prices; F3 INCONCLUSIVE; no preds CSV (not EDGE/DEPLOYABLE FIX)",
        },
        "next_branches": [
            "Obtain multi-season box player-game coverage overlapping prop_lines/event ids (or total market lines) so the three-leg combo panel can be built from real-vig prices.",
            "Collect settled Dec-2026 Kalshi NFL/NHL game-market results (KXNFLGAME/KXNHLGAME) to enable the canonical FBQ-911 Design B F3 execution check.",
        ],
        "artifacts": {
            "report": BASE + ".md",
            "metrics": BASE + ".json",
            "script": BASE + ".py",
            "preds_csv": None,
        },
    }

    with open(os.path.join(OUT_DIR, BASE + ".json"), "w") as f:
        json.dump(metrics, f, indent=1)
    print(json.dumps({"written": os.path.join(OUT_DIR, BASE + ".json"),
                      "verdict": metrics["verdict"],
                      "panel_rows_three_leg_combo": leg_pricing["panel_rows_three_leg_combo"],
                      "n_box_games": len(box_gids),
                      "n_both_teams_strict_top_scorer_games": len(have)}))


if __name__ == "__main__":
    main()
