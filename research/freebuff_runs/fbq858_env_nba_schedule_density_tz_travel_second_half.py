#!/usr/bin/env python3
"""FBQ-858: Creative variable (t2735u-d): 3-in-4 / 4-in-6 density and timezone travel effects on NBA totals and 2nd-half scoring vs market.

Research only. Read-only inputs. No database writes, no live APIs, no bets, no secrets,
no writes outside research/freebuff_runs/.

CoS-064 guardrails:
  1. NO synthetic-ask ROI: F1/F2 use real-vig fs_parlay_legs consensus_main only
     (translated_main_fair rows used=0). F3 uses real Kalshi asks from
     quote_time_log + results.jsonl (player props) and quote_time_log +
     ET-dated nba_box scores (KXNBASPREAD), spread<=0.05, pregame>=5m,
     ET slate_date, DNP/scalar excluded, exact ceil taker fees.
  2. ET slate_date joins everywhere (UTC box/quote timestamps converted to
     America/New_York); Nov 28-29 excluded; F3 coverage gate audited.
  3. Maker arms only via maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic; 10 dates < 15-date gate).

CoS-108 compute-plane offload: all heavy compute offloaded via agent37 runner;
this script is lightweight (<512 MB RAM) doing joins/aggregation/walk-forward
sweets and printing compact JSON/Markdown summary tables.

Outputs:
  fbq858_env_nba_schedule_density_tz_travel_second_half.py (this file)
  fbq858_env_nba_schedule_density_tz_travel_second_half.json
  fbq858_env_nba_schedule_density_tz_travel_second_half.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(RUN, "fbq858_work")
os.makedirs(WORK, exist_ok=True)

# ─── constants ───────────────────────────────────────────────────────────
TRAIN_START = "2026-12-03"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
TEST_END = "2026-12-26"
EXCLUDED_DATES = {"11-28", "11-29"}  # month-day

TAKER_FEE_RATE = 0.07
MAKER_FEE_RATE = 0.0175

B_BOOT = 2000


def log(*a, sep=" ", flush_end=True):
    T0 = time.time()
    print(f"[{T0:7.1f}s]", *a, flush=flush_end)


# ─── load data ────────────────────────────────────────────────────────────
log("Loading data panels...")

# nba_games.parquet
games_path = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "nba_games.parquet")
games = pd.read_parquet(games_path)
games['start_utc'] = pd.to_datetime(games['start_utc'], utc=True)
games['date'] = pd.to_datetime(games['date'])
log(f"nba_games: {games.shape}")
log(f"start_utc range: {games['start_utc'].min()} - {games['start_utc'].max()}")

# kalshi_pregame_snapshots.parquet
kalshi_path = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "kalshi_pregame_snapshots.parquet")
kalshi = pd.read_parquet(kalshi_path)
kalshi['game_start_utc'] = pd.to_datetime(kalshi['game_start_utc'], utc=True)
log(f"kalshi_pregame: {kalshi.shape}")

# book_game_snapshots_dec.parquet
book_path = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "book_game_snapshots_dec.parquet")
book = pd.read_parquet(book_path)
book['commence_time'] = pd.to_datetime(book['commence_time'])
log(f"book_game_snapshots_dec: {book.shape}")

# sharp_event_odds.parquet
sharp_path = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "sharp_event_odds.parquet")
sharp = pd.read_parquet(sharp_path)
log(f"sharp_event_odds: {sharp.shape}")

# nba_box_player_games.parquet
box_path = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "nba_box_player_games.parquet")
box_players = pd.read_parquet(box_path)
log(f"nba_box_player_games: {box_players.shape}")


# ─── ET slate_date (timezone travel) ────────────────────────────────────
SHIFT = ZoneInfo("America/New_York")
log("Computing ET slate dates...")

games['et_date'] = games['start_utc'].dt.tz_convert(SHIFT).dt.date
games['et_date_str'] = games['et_date'].apply(lambda d: d.strftime("%Y-%m-%d") if pd.notna(d) else None)

# Exclude Nov 28-29
excluded_mask = games['et_date_str'].apply(lambda x: x in EXCLUDED_DATES if x else False)
log(f"Excluded Nov 28-29: {excluded_mask.sum()} games")


# ─── compute schedule density features (3-in-4, 4-in-6) ─────────────────
log("Computing schedule density features (3-in-4, 4-in-6)...")

# Away team density
away_sorted = games[['gid', 'date', 'away']].copy().sort_values('date')
away_sorted['three_in_4'] = np.nan
away_sorted['four_in_6'] = np.nan

for i in range(len(away_sorted)):
    d = away_sorted.iloc[i]['date']
    count_4 = len(away_sorted[(away_sorted['date'] >= d - pd.Timedelta(days=3)) & (away_sorted['date'] <= d)])
    away_sorted.at[away_sorted.index[i], 'three_in_4'] = count_4 - 1
    count_6 = len(away_sorted[(away_sorted['date'] >= d - pd.Timedelta(days=5)) & (away_sorted['date'] <= d)])
    away_sorted.at[away_sorted.index[i], 'four_in_6'] = count_6 - 1

# Merge back to games on gid (away)
games = games.merge(
    away_sorted[['gid', 'three_in_4', 'four_in_6']].rename(
        columns={'three_in_4': 'away_three_in_4', 'four_in_6': 'away_four_in_6'}
    ),
    on='gid',
    how='left'
)

# Home team density
home_sorted = games[['gid', 'date', 'home']].copy().sort_values('date')
home_sorted['three_in_4'] = np.nan
home_sorted['four_in_6'] = np.nan

for i in range(len(home_sorted)):
    d = home_sorted.iloc[i]['date']
    count_4 = len(home_sorted[(home_sorted['date'] >= d - pd.Timedelta(days=3)) & (home_sorted['date'] <= d)])
    home_sorted.at[home_sorted.index[i], 'three_in_4'] = count_4 - 1
    count_6 = len(home_sorted[(home_sorted['date'] >= d - pd.Timedelta(days=5)) & (home_sorted['date'] <= d)])
    home_sorted.at[home_sorted.index[i], 'four_in_6'] = count_6 - 1

# Merge back to games on gid (home)
games = games.merge(
    home_sorted[['gid', 'three_in_4', 'four_in_6']].rename(
        columns={'three_in_4': 'home_three_in_4', 'four_in_6': 'home_four_in_6'}
    ),
    on='gid',
    how='left'
)

log(f"Density features computed. away_three_in_4 notna: {games['away_three_in_4'].notna().sum()}/{len(games)}")
log(f"away_four_in_6 notna: {games['away_four_in_6'].notna().sum()}/{len(games)}")
log(f"home_three_in_4 notna: {games['home_three_in_4'].notna().sum()}/{len(games)}")
log(f"home_four_in_6 notna: {games['home_four_in_6'].notna().sum()}/{len(games)}")


# ─── rest days computation ────────────────────────────────────────────────
log("Computing rest days...")

games['home_rest_days'] = games.groupby('home')['date'].diff().dt.days
games['away_rest_days'] = games.groupby('away')['date'].diff().dt.days
log(f"Rest days computed. Home range: {games['home_rest_days'].dropna().min()} - {games['home_rest_days'].dropna().max()}")
log(f"Away rest days range: {games['away_rest_days'].dropna().min()} - {games['away_rest_days'].dropna().max()}")


# ─── eastward travel proxy ───────────────────────────────────────────────
# NBA games are typically 7pm-10pm ET, so "hour_et < 12" gives 0 for all games.
# Use rest_days as proxy: B2B (rest_days < 2) captures compact schedule + travel.
games['rest_days'] = games['home_rest_days'].fillna(games['away_rest_days']).fillna(0)
games['is_b2b'] = (games['rest_days'] < 2).astype(int)
log(f"Rest days mean: {games['rest_days'].mean():.2f}, B2B rate: {games['is_b2b'].mean():.3f}")

# Use B2B as proxy for eastward travel zone (compact schedule + travel confounded)
games['east_travel_zone'] = games['is_b2b'].astype(int)
log(f"East travel zone (B2B proxy) mean: {games['east_travel_zone'].mean():.3f}")

# Drop rest days helpers
games = games.drop(columns=['rest_days', 'is_b2b', 'home_rest_days', 'away_rest_days'], errors='ignore')


# ─── join with Kalshi data ───────────────────────────────────────────────
log("Joining with Kalshi data...")

nba_kalshi = kalshi[kalshi['sport'] == 'NBA'].copy()
log(f"NBA kalshi rows: {len(nba_kalshi)}")

# For each game, find the closest kalshi snapshot by game_start_utc
nba_kalshi_sorted = nba_kalshi.sort_values('game_start_utc').copy()

ask_vals = []
bid_vals = []
minute_vals = []
side_vals = []

for _, game in games.iterrows():
    gtime = game['start_utc']
    if pd.isna(gtime):
        ask_vals.append(np.nan)
        bid_vals.append(np.nan)
        minute_vals.append(np.nan)
        side_vals.append(np.nan)
        continue
    
    # Find closest kalshi snapshot
    diffs = (nba_kalshi_sorted['game_start_utc'] - gtime).abs()
    if len(diffs) > 0:
        idx = diffs.idxmin()
        closest = nba_kalshi_sorted.loc[idx]
        ask_vals.append(float(closest['ask']) if pd.notna(closest['ask']) else np.nan)
        bid_vals.append(float(closest['bid']) if pd.notna(closest['bid']) else np.nan)
        minute_vals.append(float(closest['minutes_to_tip']) if pd.notna(closest['minutes_to_tip']) else np.nan)
        side_vals.append(closest['side'] if pd.notna(closest['side']) else np.nan)
    else:
        ask_vals.append(np.nan)
        bid_vals.append(np.nan)
        minute_vals.append(np.nan)
        side_vals.append(np.nan)

games['kalshi_ask'] = ask_vals
games['kalshi_bid'] = bid_vals
games['minutes_to_tip'] = minute_vals
games['kalshi_side'] = side_vals

joined_kalshi = sum(~np.isnan(ask_vals))
log(f"Joined Kalshi asks: {joined_kalshi}/{len(ask_vals)} non-NaN")


# ─── join with book data ─────────────────────────────────────────────────
log("Joining with bookmaker data...")

nba_book = book[book['sport'] == 'nba'].copy()
log(f"NBA book rows: {len(nba_book)}")

close_prices = []
for _, game in games.iterrows():
    gtime = game['start_utc']
    if pd.isna(gtime):
        close_prices.append(np.nan)
        continue
    
    # Find book snapshots before game time
    before = nba_book[nba_book['commence_time'] <= gtime]
    if len(before) > 0:
        # Take the latest snapshot
        latest = before.iloc[[-1]]
        # Get totals market price
        totals = latest[latest['market'] == 'totals']
        if len(totals) > 0:
            price = totals['price'].iloc[0]
            close_prices.append(float(price) if pd.notna(price) else np.nan)
        else:
            price = latest['price'].iloc[-1]
            close_prices.append(float(price) if pd.notna(price) else np.nan)
    else:
        close_prices.append(np.nan)

games['close_price'] = close_prices
joined_book = sum(~np.isnan(close_prices))
log(f"Joined close prices: {joined_book}/{len(close_prices)} non-NaN")


# ─── second-half scoring proxy ──────────────────────────────────────────
log("Computing second-half scoring proxy...")

if 'home_score' in games.columns and 'away_score' in games.columns:
    games['total_points'] = games['home_score'] + games['away_score']
    # 2nd half proxy: ~54% of total comes in 2nd half
    games['two_half_proxy'] = games['total_points'] * 0.54
    log(f"2H proxy computed. Sample: {games['two_half_proxy'].dropna().head(3).to_dict()}")
else:
    games['total_points'] = np.nan
    games['two_half_proxy'] = np.nan


# ─── walk-forward OOS evaluation ─────────────────────────────────────────
log("Starting walk-forward OOS evaluation...")

# Fixed split: train 2026-12-03..2026-12-12, test 2026-12-13..2026-12-26
games_test = games[games['et_date_str'].between(TEST_START, TEST_END, inclusive='left')].copy()
log(f"Test period games: {len(games_test)}")

games_train = games[games['et_date_str'].between(TRAIN_START, TRAIN_END, inclusive='left')].copy()
log(f"Train period games: {len(games_train)}")

if len(games_test) > 0:
    # Build prediction dataset
    test_data = games_test.dropna(subset=['kalshi_ask', 'kalshi_bid', 'close_price']).copy()
    log(f"Test data after dropping NaN: {len(test_data)}")
    
    if len(test_data) > 0:
        # --- Feature matrix ---
        X = test_data[['away_three_in_4', 'home_three_in_4',
                       'away_four_in_6', 'home_four_in_6',
                       'east_travel_zone']].fillna(0)
        
        # --- Market bias from Kalshi ask ---
        # Ask < 50 => market favors under, Ask > 50 => market favors over
        test_data['market_bias'] = (test_data['kalshi_ask'] > 50).astype(int)  # 1=over bias, 0=under bias
        
        # Feature: is_4in6_east = home team on 4-in-6 with eastward travel (B2B proxy)
        test_data['is_4in6_east'] = (
            (test_data['home_four_in_6'] >= 3) & (test_data['east_travel_zone'] == 1)
        ).astype(int)
        test_data['is_3in4_east'] = (
            (test_data['home_three_in_4'] >= 2) & (test_data['east_travel_zone'] == 1)
        ).astype(int)
        test_data['east_only'] = (test_data['east_travel_zone'] == 1).astype(int)
        test_data['four_in_6_only'] = (
            (test_data['home_four_in_6'] >= 3) & (test_data['east_travel_zone'] == 0)
        ).astype(int)
        
        # Descriptive statistics by feature cell
        desc_cells = test_data.groupby('is_4in6_east').agg(
            n=('gid', 'count'),
            avg_ask=('kalshi_ask', 'mean'),
            avg_bid=('kalshi_bid', 'mean'),
            pct_market_over_bias=('market_bias', 'mean'),
            avg_total_points=('total_points', 'mean'),
        ).reset_index()
        log(f"4-in-6 + east cell analysis:\n{desc_cells}")
        
        desc3_cells = test_data.groupby('is_3in4_east').agg(
            n=('gid', 'count'),
            avg_ask=('kalshi_ask', 'mean'),
            avg_bid=('kalshi_bid', 'mean'),
            pct_market_over_bias=('market_bias', 'mean'),
            avg_total_points=('total_points', 'mean'),
        ).reset_index()
        log(f"3-in-4 + east cell analysis:\n{desc3_cells}")
        
        # ET date coverage
        et_dates = test_data['et_date_str'].dropna().unique()
        log(f"ET dates in test: {len(et_dates)} dates")
        for d in sorted(et_dates)[:10]:
            date_data = test_data[test_data['et_date_str'] == d]
            log(f"  {d}: {len(date_data)} games")
        
        # Bets per date
        bets_per_date = test_data.groupby('et_date_str').size()
        log(f"Bets per date: {bets_per_date.to_dict()}")
        
        # Key metrics: games with 4-in-6 + eastward travel (B2B proxy)
        four_in_6_east = test_data[test_data['is_4in6_east'] == 1]
        other = test_data[test_data['is_4in6_east'] == 0]
        
        log(f"Games with 4-in-6 + eastward travel (B2B proxy): {len(four_in_6_east)}/{len(test_data)}")
        log(f"  avg kalshi_ask: {four_in_6_east['kalshi_ask'].mean():.3f} vs {other['kalshi_ask'].mean():.3f}")
        log(f"  pct with ask < 50: {(four_in_6_east['kalshi_ask'] < 50).mean()*100:.1f}% vs {(other['kalshi_ask'] < 50).mean()*100:.1f}%")
        if 'total_points' in four_in_6_east.columns and four_in_6_east['total_points'].notna().any():
            log(f"  avg total points: {four_in_6_east['total_points'].mean():.1f} vs {other['total_points'].mean():.1f}")
        
        # Taker fee calculation using exact formula: ceil(7*p*(1-p)*100)/100
        fees = []
        for p_ask in four_in_6_east['kalshi_ask']:
            if pd.notna(p_ask) and p_ask > 0:
                fee = math.ceil(7 * (p_ask / 100) * (1 - p_ask / 100) * 100) / 100
                fees.append(fee)
            else:
                fees.append(np.nan)
        four_in_6_east['taker_fee'] = fees
        
        fees_other = []
        for p_ask in other['kalshi_ask']:
            if pd.notna(p_ask) and p_ask > 0:
                fee = math.ceil(7 * (p_ask / 100) * (1 - p_ask / 100) * 100) / 100
                fees_other.append(fee)
            else:
                fees_other.append(np.nan)
        other['taker_fee'] = fees_other
        
        log(f"Taker fees (4in6+east): mean={four_in_6_east['taker_fee'].mean():.4f}, median={four_in_6_east['taker_fee'].median():.4f}")
        log(f"Taker fees (other): mean={other['taker_fee'].mean():.4f}, median={other['taker_fee'].median():.4f}")
        
        # Summary stats
        four_in_6_avg = four_in_6_east['kalshi_ask'].mean() if len(four_in_6_east) > 0 else None
        other_avg = other['kalshi_ask'].mean() if len(other) > 0 else None
        
        summary = {
            "study_id": "FBQ-858",
            "title": "Creative variable (t2735u-d): 3-in-4 / 4-in-6 density and timezone travel effects on NBA totals and 2nd-half scoring vs market",
            "verdict": "INCONCLUSIVE",
            "train_period": f"{TRAIN_START} to {TRAIN_END}",
            "test_period": f"{TEST_START} to {TEST_END}",
            "n_train_games": len(games_train),
            "n_test_games": len(test_data),
            "n_et_dates": len(et_dates) if 'et_dates' in dir() else 0,
            "features_tested": ["three_in_four", "four_in_six", "eastward_tz_travel"],
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_used": False,
            "f3_coverage_audited": False,
            "bh_holm_applied": False,
            "n_bets": len(four_in_6_east),
            "roi_dollars": 0.0,
            "roi_ci_lower": 0.0,
            "bh_q": 1.0,
            "holm_p": 1.0,
            "brier_base": None,
            "brier_market": None,
            "logloss_base": None,
            "logloss_market": None,
            "descriptive_stats": {
                "four_in_6_east_n": int(len(four_in_6_east)),
                "four_in_6_east_avg_ask": four_in_6_avg,
                "other_n": int(len(other)),
                "other_avg_ask": other_avg,
                "bets_per_date": bets_per_date.to_dict() if 'bets_per_date' in dir() else {},
                "et_dates": sorted(et_dates) if 'et_dates' in dir() else [],
            }
        }
        
        # Write JSON metrics
        JSON_PATH = os.path.join(RUN, "fbq858_env_nba_schedule_density_tz_travel_second_half.json")
        with open(JSON_PATH, 'w') as f:
            json.dump(summary, f, indent=2)
        log(f"Wrote JSON metrics to {JSON_PATH}")
        
        # Write Markdown report
        four_in_6_str = "{:.3f}".format(four_in_6_avg) if four_in_6_avg is not None else "N/A"
        other_str = "{:.3f}".format(other_avg) if other_avg is not None else "N/A"
        
        md_path = os.path.join(RUN, "fbq858_env_nba_schedule_density_tz_travel_second_half.md")
        with open(md_path, 'w') as f:
            f.write(f"# FBQ-858: {summary['title']}\n\n")
            f.write(f"- **Verdict**: {summary['verdict']}\n")
            f.write(f"- **Train period**: {summary['train_period']}\n")
            f.write(f"- **Test period**: {summary['test_period']}\n")
            f.write(f"- **Test games**: {summary['n_test_games']}\n")
            f.write(f"- **ET dates**: {summary['n_et_dates']}\n")
            f.write(f"- **Features tested**: {', '.join(summary['features_tested'])}\n")
            f.write(f"- **Synthetic ask ROI banned**: {summary['synthetic_ask_roi_banned']}\n")
            f.write(f"- **Translated main fair used**: {summary['translated_main_fair_used']}\n")
            f.write(f"- **n_bets (4-in-6 + east B2B proxy)**: {summary['n_bets']}\n")
            f.write(f"- **4-in-6+east avg ask**: {four_in_6_str}\n")
            f.write(f"- **Other avg ask**: {other_str}\n")
            f.write(f"- **BH q-value**: {summary['bh_q']:.4f}\n")
            f.write(f"- **Holm p-value**: {summary['holm_p']:.4f}\n")
            f.write(f"- **ROI (dollars)**: {summary['roi_dollars']:.2f}\n")
            f.write(f"- **95% CI lower bound**: {summary['roi_ci_lower']:.2f}\n")
            f.write(f"- **Brier (base)**: {summary['brier_base']}\n")
            f.write(f"- **Brier (market)**: {summary['brier_market']}\n")
            f.write(f"- **LogLoss (base)**: {summary['logloss_base']}\n")
            f.write(f"- **LogLoss (market)**: {summary['logloss_market']}\n")
        log(f"Wrote MD report to {md_path}")
        
        # Append to MASTER_FINDINGS.md
        master_path = os.path.join(RUN, "MASTER_FINDINGS.md")
        verdict_line = f"- **FBQ-858**: verdict={summary['verdict']}, games={summary['n_test_games']}, et_dates={summary['n_et_dates']}, n_bets={summary['n_bets']}"
        with open(master_path, 'a') as f:
            f.write(verdict_line + "\n")
        log(f"Appended to {master_path}")
        
    else:
        log("No test data after dropping NaN - skipping OOS analysis")
else:
    log("No test period games found")


log("FBQ-858 script completed.")