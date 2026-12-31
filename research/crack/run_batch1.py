#!/usr/bin/env python3
"""Batch 1 Market-Cracking Empirical Tests (research/crack/run_batch1.py).

Tests 12 preregistered hypotheses from research/crack/HYPOTHESES.md strictly on
pre-holdout data (game_date < 2026-12-28) using research/crack/harness.py.
Opens all databases strictly read-only. Never places bets.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research.crack.harness import (
    american_to_decimal,
    american_to_implied,
    evaluate_signal,
    kalshi_taker_fee,
    run_batch,
    two_way_novig,
    update_scoreboard,
)

HOLDOUT = "2026-12-28"
OUT_JSON = Path(__file__).resolve().parent / "batch1_results.json"


def _load_shadow_v2() -> pd.DataFrame:
    p = REPO_ROOT / "research/shadow_markets/shadow_kalshi_scored_v2.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    df = pd.DataFrame(rows)
    df = df[df["game_date"].astype(str) < HOLDOUT].copy()
    df["eval_ask_f"] = pd.to_numeric(df["eval_ask"].fillna(df["ask"]), errors="coerce")
    df["hit_f"] = pd.to_numeric(df["hit"], errors="coerce")
    return df


def _audit_kalshi_ladder_monotonicity() -> dict:
    """Scan snapshots.db:kalshi_ladder_snapshot (pregame < 2026-12-28) for monotonicity violations.

    STRICTLY restricted to positive-threshold Over/at-least ladders (PROP:% and TOTAL with line > 0),
    excluding negative spreads where a higher numeric line (-25.5 vs -26.5) is EASIER to cover.
    """
    con = sqlite3.connect(f"file:{REPO_ROOT}/data/snapshots.db?mode=ro", uri=True)
    df = pd.read_sql_query(
        """
        SELECT league, event_id, start_utc, market, player_norm, slot, line, yes_bid, yes_ask, no_bid, no_ask
        FROM kalshi_ladder_snapshot
        WHERE start_utc IS NOT NULL AND start_utc < '2026-12-28'
          AND fetched_at < start_utc
          AND (market LIKE 'PROP:%' OR market = 'TOTAL')
          AND line IS NOT NULL AND line > 0
          AND yes_ask IS NOT NULL AND yes_bid IS NOT NULL
          AND yes_ask > 0.01 AND yes_ask < 0.99 AND yes_bid > 0.01 AND yes_bid < 0.99
        LIMIT 250000
        """,
        con,
    )
    con.close()
    if df.empty:
        return {"rows_scanned": 0, "ladders_scanned": 0, "adjacent_pairs": 0, "strict_arb_after_fee": 0}

    grp_cols = ["league", "event_id", "market", "player_norm", "slot"]
    df = df.sort_values(grp_cols + ["line"])
    ladders = 0
    pairs = 0
    ask_inversions = 0
    strict_arb_raw = 0
    strict_arb_after_fee = 0
    examples = []

    for key, g in df.groupby(grp_cols, sort=False):
        g = g.drop_duplicates(subset=["line"])
        if len(g) < 2:
            continue
        ladders += 1
        lines = g["line"].to_numpy()
        y_ask = g["yes_ask"].to_numpy()
        y_bid = g["yes_bid"].to_numpy()
        for i in range(len(lines) - 1):
            if lines[i + 1] <= lines[i]:
                continue
            pairs += 1
            if y_ask[i + 1] > y_ask[i] + 0.005:
                ask_inversions += 1
            if y_bid[i + 1] > y_ask[i]:
                strict_arb_raw += 1
                f_cost = float(kalshi_taker_fee(y_ask[i]) + kalshi_taker_fee(1.0 - y_bid[i + 1]))
                if (y_bid[i + 1] - y_ask[i]) > f_cost:
                    strict_arb_after_fee += 1
                    if len(examples) < 5:
                        examples.append({
                            "key": [str(x) for x in key],
                            "line_lo": float(lines[i]), "ask_lo": float(y_ask[i]),
                            "line_hi": float(lines[i + 1]), "bid_hi": float(y_bid[i + 1]),
                            "net_arb": round(float(y_bid[i + 1] - y_ask[i] - f_cost), 4),
                        })
    return {
        "scope": "PROP:% and TOTAL positive-threshold Over ladders only (negative spreads excluded)",
        "rows_scanned": int(len(df)),
        "ladders_scanned": int(ladders),
        "adjacent_pairs": int(pairs),
        "ask_inversions": int(ask_inversions),
        "ask_inversion_rate": round(ask_inversions / max(pairs, 1), 6),
        "strict_arb_raw": int(strict_arb_raw),
        "strict_arb_after_fee": int(strict_arb_after_fee),
        "examples": examples,
    }


def _audit_rfq_combos() -> dict:
    p = REPO_ROOT / "data/real_kalshi_combos.jsonl"
    rows = [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
    pre = [r for r in rows if str(r.get("placed_at", ""))[:10] < HOLDOUT]
    costs = [float(r.get("cost") or 0) for r in pre if r.get("cost") is not None]
    fees = [float(r.get("fees") or 0) for r in pre if r.get("fees") is not None]
    max_pays = [float(r.get("max_payout") or 0) for r in pre if r.get("max_payout") is not None]
    implied_ps = [c / mp for c, mp in zip(costs, max_pays) if mp > 0 and c > 0]
    fee_ratios = [f / c for f, c in zip(fees, costs) if c > 0]
    graded = [r for r in pre if r.get("result") in ("win", "loss", "won", "lost", 1, 0, True, False)]
    return {
        "n_preholdout_combos": len(pre),
        "n_graded": len(graded),
        "total_cost_usd": round(sum(costs), 2),
        "total_fees_usd": round(sum(fees), 2),
        "median_implied_joint_p": round(float(np.median(implied_ps)), 6) if implied_ps else None,
        "median_multiplier": round(float(1.0 / np.median(implied_ps)), 1) if implied_ps else None,
        "median_fee_pct_of_cost": round(float(np.median(fee_ratios) * 100), 2) if fee_ratios else None,
    }


def main() -> None:
    results = []
    diagnostics = {}
    sv2 = _load_shadow_v2()

    # 1. CRK-002: NBA Spread Residual-vs-Market on Kalshi
    nba_sp = sv2[(sv2["sport"] == "NBA") & (sv2["market"] == "SPREAD") & sv2["eval_ask_f"].notna() & sv2["p_residual"].notna()].copy()
    nba_sp_fee = kalshi_taker_fee(nba_sp["eval_ask_f"].to_numpy())
    nba_sp_sel = nba_sp[nba_sp["p_residual"].to_numpy() > (nba_sp["eval_ask_f"].to_numpy() + nba_sp_fee)]
    results.append(evaluate_signal(
        hypothesis_id="CRK-002",
        title="NBA Spread Residual-vs-Market (Kalshi)",
        sport="NBA",
        market="SPREAD",
        y=nba_sp_sel["hit_f"].to_numpy(),
        market_p=nba_sp_sel["eval_ask_f"].to_numpy(),
        model_p=nba_sp_sel["p_residual"].to_numpy(),
        game_ids=nba_sp_sel["game_id"].astype(str).to_numpy(),
        game_dates=nba_sp_sel["game_date"].astype(str).to_numpy(),
        price_kind="kalshi",
        batch_name="crack_batch1",
        sports_cause="Opponent-adjusted SRS, pace, rest, and injury margin differentials vs retail Kalshi spread ladder.",
        notes=f"Selected {len(nba_sp_sel)}/{len(nba_sp)} NBA spread legs where p_residual > ask + fee.",
    ))

    # 2. CRK-002b: All-Sport Residual-vs-Market on Kalshi
    all_res = sv2[sv2["eval_ask_f"].notna() & sv2["p_residual"].notna()].copy()
    all_fee = kalshi_taker_fee(all_res["eval_ask_f"].to_numpy())
    all_sel = all_res[all_res["p_residual"].to_numpy() > (all_res["eval_ask_f"].to_numpy() + all_fee)]
    results.append(evaluate_signal(
        hypothesis_id="CRK-002b",
        title="All-Sport Residual-vs-Market (Kalshi)",
        sport="ALL",
        market="GAME_LINES",
        y=all_sel["hit_f"].to_numpy(),
        market_p=all_sel["eval_ask_f"].to_numpy(),
        model_p=all_sel["p_residual"].to_numpy(),
        game_ids=all_sel["game_id"].astype(str).to_numpy(),
        game_dates=all_sel["game_date"].astype(str).to_numpy(),
        price_kind="kalshi",
        batch_name="crack_batch1",
        sports_cause="Cross-sport opponent-adjusted SRS/pace/injury/goalie residuals vs Kalshi ask+fee.",
        notes=f"Selected {len(all_sel)}/{len(all_res)} legs where p_residual > ask + fee.",
    ))

    # 3. CRK-006: H2a Expected-Blowout Feature (NO-side Kalshi)
    h2a_df = sv2[sv2["eval_ask_f"].notna() & sv2["srs_mgn_diff"].notna()].copy()
    h2a_df["abs_srs"] = h2a_df["srs_mgn_diff"].abs()
    q65 = float(h2a_df["abs_srs"].quantile(0.65))
    h2a_hi = h2a_df[(h2a_df["abs_srs"] >= q65) & (h2a_df["side"].str.lower() == "no")]
    results.append(evaluate_signal(
        hypothesis_id="CRK-006",
        title="H2a Expected-Blowout SRS (NO-side Kalshi)",
        sport="ALL",
        market="ALT_GAME_LINES",
        y=h2a_hi["hit_f"].to_numpy(),
        market_p=h2a_hi["eval_ask_f"].to_numpy(),
        game_ids=h2a_hi["game_id"].astype(str).to_numpy(),
        game_dates=h2a_hi["game_date"].astype(str).to_numpy(),
        price_kind="kalshi",
        batch_name="crack_batch1",
        sports_cause="Large pregame SRS mismatch increases 4Q starter benching & garbage-time variance on ceiling NO legs.",
        notes=f"Top 35% |srs_mgn_diff| >= {q65:.2f}, NO side only.",
    ))

    # 4. CRK-008a: Kalshi NO-side 0.80-0.95 Band (shadow_kalshi_scored_v2.jsonl)
    sv_no = sv2[(sv2["side"].str.lower() == "no") & (sv2["eval_ask_f"] >= 0.80) & (sv2["eval_ask_f"] <= 0.95)]
    results.append(evaluate_signal(
        hypothesis_id="CRK-008a",
        title="Kalshi NO-Side 0.80-0.95 Band (Retail YES Tax)",
        sport="ALL",
        market="KALSHI_GAME_LINES",
        y=sv_no["hit_f"].to_numpy(),
        market_p=sv_no["eval_ask_f"].to_numpy(),
        game_ids=sv_no["game_id"].astype(str).to_numpy(),
        game_dates=sv_no["game_date"].astype(str).to_numpy(),
        price_kind="kalshi",
        batch_name="crack_batch1",
        sports_cause="Retail bettors disproportionately buy YES (overs/favorites), leaving NO ceilings potentially underpriced.",
        notes="Audited pre-holdout Kalshi legs from shadow_kalshi_scored_v2.jsonl.",
    ))

    # 5. CRK-008b: Kalshi YES-side 0.80-0.95 Band (shadow_kalshi_scored_v2.jsonl)
    sv_yes = sv2[(sv2["side"].str.lower() == "yes") & (sv2["eval_ask_f"] >= 0.80) & (sv2["eval_ask_f"] <= 0.95)]
    results.append(evaluate_signal(
        hypothesis_id="CRK-008b",
        title="Kalshi YES-Side 0.80-0.95 Band (Control)",
        sport="ALL",
        market="KALSHI_GAME_LINES",
        y=sv_yes["hit_f"].to_numpy(),
        market_p=sv_yes["eval_ask_f"].to_numpy(),
        game_ids=sv_yes["game_id"].astype(str).to_numpy(),
        game_dates=sv_yes["game_date"].astype(str).to_numpy(),
        price_kind="kalshi",
        batch_name="crack_batch1",
        sports_cause="Direct YES-side control against CRK-008a in identical 0.80-0.95 ask band.",
        notes="Audited pre-holdout Kalshi legs from shadow_kalshi_scored_v2.jsonl.",
    ))

    # 6. CRK-009: Favorite-Longshot Bias on Sportsbook Alt Ladders
    alts = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/real_oddsapi_alts.parquet")
    alts["game_date"] = alts["game_date"].astype(str).str.slice(0, 10)
    alts = alts[alts["game_date"] < HOLDOUT].copy()
    alts_fav = alts[(alts["implied_ask"] >= 0.80) & (alts["implied_ask"] <= 0.95)]
    results.append(evaluate_signal(
        hypothesis_id="CRK-009",
        title="Favorite-Longshot Bias (Sportsbook Alt Favorites 0.80-0.95)",
        sport="NBA/NCAAB/NFL",
        market="ALT_LADDERS",
        y=alts_fav["actual_hit"].to_numpy(),
        market_p=alts_fav["implied_ask"].to_numpy(),
        game_ids=alts_fav["game_id"].astype(str).to_numpy(),
        game_dates=alts_fav["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Alt-ladder vig structure and recreational longshot demand can compress or widen heavy-favorite pricing.",
        notes="real_oddsapi_alts.parquet implied_ask in [0.80, 0.95], vigged executable price.",
    ))

    # 7. CRK-018: NBA Close-Spread Foul-Game Total Over (|spread| <= 4.5)
    nba_tot = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/NBA_TOTAL_R2.parquet")
    nba_tot["game_date"] = nba_tot["game_date"].astype(str).str.slice(0, 10)
    nba_tot = nba_tot[nba_tot["game_date"] < HOLDOUT].copy()
    nba_tot = nba_tot[nba_tot["over_odds"].notna() & nba_tot["under_odds"].notna() & nba_tot["home_spread"].notna()]
    nba_close = nba_tot[nba_tot["home_spread"].abs() <= 4.5]
    dec_ov = american_to_decimal(nba_close["over_odds"].to_numpy())
    p_ov_vig = 1.0 / dec_ov
    p_un_vig = american_to_implied(nba_close["under_odds"].to_numpy())
    p_ov_nv, _ = two_way_novig(p_ov_vig, p_un_vig)
    results.append(evaluate_signal(
        hypothesis_id="CRK-018",
        title="NBA Close-Spread Foul-Game Total Over (|spread|<=4.5)",
        sport="NBA",
        market="TOTAL",
        y=nba_close["y"].to_numpy(),
        market_p=p_ov_vig,
        novig_p=p_ov_nv,
        decimal_odds=dec_ov,
        game_ids=nba_close["game_id"].astype(str).to_numpy(),
        game_dates=nba_close["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Close games trigger late intentional fouling and OT vs blowout clock-dribbling.",
        notes="NBA_TOTAL_R2.parquet real vigged Over odds.",
    ))

    # 8. CRK-022: NFL Key-Number Hook Spreads (-2.5/-6.5/+3.5/+7.5)
    nfl_sp = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/NFL_SPREAD_R2.parquet")
    nfl_sp["game_date"] = nfl_sp["game_date"].astype(str).str.slice(0, 10)
    nfl_sp = nfl_sp[nfl_sp["game_date"] < HOLDOUT].copy()
    nfl_sp = nfl_sp[nfl_sp["home_spread_odds"].notna() & nfl_sp["away_spread_odds"].notna() & nfl_sp["home_spread"].notna()]
    nfl_key = nfl_sp[nfl_sp["home_spread"].isin([-2.5, -6.5, 3.5, 7.5])]
    dec_h = american_to_decimal(nfl_key["home_spread_odds"].to_numpy())
    p_h_vig = 1.0 / dec_h
    p_a_vig = american_to_implied(nfl_key["away_spread_odds"].to_numpy())
    p_h_nv, _ = two_way_novig(p_h_vig, p_a_vig)
    results.append(evaluate_signal(
        hypothesis_id="CRK-022",
        title="NFL Key-Number Hook Spreads (-2.5/-6.5/+3.5/+7.5)",
        sport="NFL",
        market="SPREAD",
        y=nfl_key["y"].to_numpy(),
        market_p=p_h_vig,
        novig_p=p_h_nv,
        decimal_odds=dec_h,
        game_ids=nfl_key["game_id"].astype(str).to_numpy(),
        game_dates=nfl_key["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Discrete NFL scoring mass at 3 and 7 makes key-number hooks valuable if under-juiced.",
        notes="NFL_SPREAD_R2.parquet real vigged home spread odds.",
    ))

    # 9. CRK-027: NFL High-Wind Outdoor Under (wind >= 15 mph)
    nfl_tot = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/NFL_TOTAL_R2.parquet")
    nfl_tot["game_date"] = nfl_tot["game_date"].astype(str).str.slice(0, 10)
    nfl_tot = nfl_tot[nfl_tot["game_date"] < HOLDOUT].copy()
    nfl_tot = nfl_tot[nfl_tot["over_odds"].notna() & nfl_tot["under_odds"].notna() & nfl_tot["wind"].notna()]
    nfl_wind = nfl_tot[nfl_tot["wind"] >= 15.0]
    dec_un = american_to_decimal(nfl_wind["under_odds"].to_numpy())
    p_un_vig = 1.0 / dec_un
    p_ov_vig = american_to_implied(nfl_wind["over_odds"].to_numpy())
    _, p_un_nv = two_way_novig(p_ov_vig, p_un_vig)
    results.append(evaluate_signal(
        hypothesis_id="CRK-027",
        title="NFL High-Wind Outdoor Under (wind >= 15 mph)",
        sport="NFL",
        market="TOTAL",
        y=(1 - nfl_wind["y"].to_numpy()),
        market_p=p_un_vig,
        novig_p=p_un_nv,
        decimal_odds=dec_un,
        game_ids=nfl_wind["game_id"].astype(str).to_numpy(),
        game_dates=nfl_wind["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Crosswinds >= 15 mph depress deep-pass completion rate and long FG accuracy.",
        notes="NFL_TOTAL_R2.parquet real vigged Under odds.",
    ))

    # 10. CRK-032: NBA High-Dispersion Steam Follow
    nba_sp_r2 = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/NBA_SPREAD_R2.parquet")
    nba_sp_r2["game_date"] = nba_sp_r2["game_date"].astype(str).str.slice(0, 10)
    nba_sp_r2 = nba_sp_r2[nba_sp_r2["game_date"] < HOLDOUT].copy()
    nba_sp_r2 = nba_sp_r2[nba_sp_r2["home_spread_odds"].notna() & nba_sp_r2["away_spread_odds"].notna() & nba_sp_r2["spread_std"].notna() & nba_sp_r2["spread_move"].notna()]
    disp_q80 = float(nba_sp_r2["spread_std"].quantile(0.80))
    hi_disp = nba_sp_r2[(nba_sp_r2["spread_std"] >= disp_q80) & (nba_sp_r2["spread_move"].abs() >= 1.0)].copy()
    bet_home = (hi_disp["spread_move"].to_numpy() < 0)
    y_disp = np.where(bet_home, hi_disp["y"].to_numpy(), 1.0 - hi_disp["y"].to_numpy())
    dec_h_d = american_to_decimal(hi_disp["home_spread_odds"].to_numpy())
    dec_a_d = american_to_decimal(hi_disp["away_spread_odds"].to_numpy())
    dec_d = np.where(bet_home, dec_h_d, dec_a_d)
    p_h_nv_d, p_a_nv_d = two_way_novig(1.0 / dec_h_d, 1.0 / dec_a_d)
    p_nv_d = np.where(bet_home, p_h_nv_d, p_a_nv_d)
    results.append(evaluate_signal(
        hypothesis_id="CRK-032",
        title="NBA High-Dispersion Steam Follow (spread_std top 20%)",
        sport="NBA",
        market="SPREAD",
        y=y_disp,
        market_p=1.0 / dec_d,
        novig_p=p_nv_d,
        decimal_odds=dec_d,
        game_ids=hi_disp["game_id"].astype(str).to_numpy(),
        game_dates=hi_disp["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="High cross-book spread dispersion + >=1pt steam reflects unsettled injury/sharp information.",
        notes=f"NBA_SPREAD_R2.parquet spread_std >= {disp_q80:.2f} and |spread_move| >= 1.0.",
    ))

    # 11. CRK-043: NCAAB Tempo-Gap Under (L10 exp_total <= line - 6)
    nc_tot = pd.read_parquet(REPO_ROOT / "research/bettor_society/data_r2/NCAAB_TOTAL_R2.parquet")
    nc_tot["game_date"] = nc_tot["game_date"].astype(str).str.slice(0, 10)
    nc_tot = nc_tot[nc_tot["game_date"] < HOLDOUT].copy()
    nc_tot = nc_tot[nc_tot["over_odds"].notna() & nc_tot["under_odds"].notna() & nc_tot["total_gap_l10"].notna()]
    nc_un = nc_tot[nc_tot["total_gap_l10"] <= -6.0]
    dec_nu = american_to_decimal(nc_un["under_odds"].to_numpy())
    p_nu_vig = 1.0 / dec_nu
    p_no_vig = american_to_implied(nc_un["over_odds"].to_numpy())
    _, p_nu_nv = two_way_novig(p_no_vig, p_nu_vig)
    results.append(evaluate_signal(
        hypothesis_id="CRK-043",
        title="NCAAB Tempo-Gap Under (L10 exp_total <= line - 6)",
        sport="NCAAB",
        market="TOTAL",
        y=(1 - nc_un["y"].to_numpy()),
        market_p=p_nu_vig,
        novig_p=p_nu_nv,
        decimal_odds=dec_nu,
        game_ids=nc_un["game_id"].astype(str).to_numpy(),
        game_dates=nc_un["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Slow-tempo college teams drag down possessions when books anchor totals to season averages.",
        notes="NCAAB_TOTAL_R2.parquet real vigged Under odds.",
    ))

    # 12. CRK-017: NBA Road B2B Fatigue Under
    nba_b2b = nba_tot[(nba_tot["a_b2b"] == 1) & (nba_tot["h_b2b"] == 0)]
    dec_bu = american_to_decimal(nba_b2b["under_odds"].to_numpy())
    p_bu_vig = 1.0 / dec_bu
    p_bo_vig = american_to_implied(nba_b2b["over_odds"].to_numpy())
    _, p_bu_nv = two_way_novig(p_bo_vig, p_bu_vig)
    results.append(evaluate_signal(
        hypothesis_id="CRK-017",
        title="NBA Road B2B Fatigue Under (away B2B vs rested home)",
        sport="NBA",
        market="TOTAL",
        y=(1 - nba_b2b["y"].to_numpy()),
        market_p=p_bu_vig,
        novig_p=p_bu_nv,
        decimal_odds=dec_bu,
        game_ids=nba_b2b["game_id"].astype(str).to_numpy(),
        game_dates=nba_b2b["game_date"].to_numpy(),
        price_kind="sportsbook",
        batch_name="crack_batch1",
        sports_cause="Road teams on 2nd night of B2B show slower pace and 4Q legs fatigue.",
        notes="NBA_TOTAL_R2.parquet real vigged Under odds.",
    ))

    # Apply BH-FDR across the full 12-hypothesis batch
    results = run_batch(results, batch_name="crack_batch1")

    # Structural audits
    diagnostics["crk003_ladder_monotonicity"] = _audit_kalshi_ladder_monotonicity()
    diagnostics["crk005_020_rfq_combos"] = _audit_rfq_combos()
    diagnostics["pm_db_data_quality_note"] = (
        "pm.db:pm_prices stores Kalshi prices divided by 10000 (0.0051 = 51c) and has selective "
        "ticker coverage (many losing complementary outcome tickers have 0 rows in pm_prices; "
        "156k/157k settled markets lack game_start). Excluded from Batch 1 directional claims until "
        "Data Guardian audits symmetric winner/loser coverage."
    )

    OUT_JSON.write_text(json.dumps({"results": results, "diagnostics": diagnostics}, indent=2) + "\n")
    update_scoreboard(results)

    print("=== CRACK BATCH 1 SUMMARY (m =", len(results), ") ===")
    for r in results:
        e = r["edge_vs_price_after_fee"]
        ci = r["edge_ci_95"]
        print(
            f"{r['hypothesis_id']:9s} | {r['sport']:13s} | n={r['n']:5d} ({r['n_games']:4d}g) | "
            f"edge={e*100:+6.2f}pp CI=[{ci[0]*100:+6.2f},{ci[1]*100:+6.2f}] | "
            f"ROI={r['roi_after_fee']*100:+6.2f}% | dLL={r['delta_logloss']:+.5f} | "
            f"p={r['p_value']:.4f} q={r['q_value']:.4f} | {r['status']}"
        )
    print("\n=== STRUCTURAL DIAGNOSTICS ===")
    print(json.dumps(diagnostics, indent=2))


if __name__ == "__main__":
    main()
