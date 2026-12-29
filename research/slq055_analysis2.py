"""SLQ-055: Empirical OOS Head-to-Head Comparison of 5 Architectures"""

import numpy as np
import pandas as pd
import json
import math
from pathlib import Path
from scipy import stats

# ============================================================
# CONFIGURATION
# ============================================================

P_ARMS = [10.0, 25.0, 50.0, 100.0]
K_CHAINS = [2, 3, 4, 5]
M_STAGGER = [2, 3, 5]
SUB25_CUT = 1.0854387746785377
FEE_TAKER_RATE = 0.07
B0_GRID = [10, 25, 50, 100]  # discrete bankroll amounts in dollars

# Architecture configs
ARCH_CONFIGS = {
    'A0': {'name': 'Daily pure taker singles', 'K': 1, 'same_night': False, 'ratchet': False, 'stagger': False},
    'A1': {'name': 'Same-night K-leg RFQ combo', 'K': None, 'same_night': True, 'ratchet': False, 'stagger': False},
    'A2': {'name': 'Cross-day K-stage full-rollover', 'K': None, 'same_night': False, 'ratchet': False, 'stagger': False},
    'A3': {'name': 'Cross-day K-stage Principal-Lock Ratchet', 'K': None, 'same_night': False, 'ratchet': True, 'stagger': False},
    'A4': {'name': 'Overlapping Staggered Chains', 'K': None, 'same_night': False, 'ratchet': False, 'stagger': True},
}

# ============================================================
# LOAD DATA
# ============================================================

print("Loading data...")

# F1/F2 legs (real-vig only, no translated_main_fair)
legs_f1f2 = pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_parlay_legs.parquet')
legs_f1f2 = legs_f1f2[legs_f1f2['price_source'].isin(['consensus_main', 'book_contract'])].copy()

# F3 forward legs (real Kalshi asks)
legs_f3 = pd.read_parquet('/workspace/master-betting/research/freebuff_runs/fs_parlay_forward_legs.parquet')

# Results jsonl
with open('/workspace/master-betting/research/forward_tracker/results.jsonl') as f:
    results_data = [json.loads(line) for line in f]
results_df = pd.DataFrame(results_data)

# Real_kalshi combos
with open('/workspace/master-betting/data/real_kalshi_combos.jsonl') as f:
    combo_data = [json.loads(line) for line in f]
combos_df = pd.DataFrame(combo_data)

# ============================================================
# HELPER: Taker fee and bet modeling
# ============================================================

def taker_fee(p):
    return math.ceil(0.07 * p * (1 - p) * 100) / 100

def place_taker_bet(ask, bankroll, kelly_fraction=0.25):
    """Place a taker bet on a leg with given ask price.
    Returns: (contracts, cost, fee, net_win, net_lose)
    - contracts: number of $1 contracts (floor at $1 minimum)
    - cost: total cost = ask * contracts + taker_fee * contracts
    - fee: taker fee per contract
    - net_win: $1 * contracts - cost (if win)
    - net_lose: -cost (if lose, but actually just -ask * contracts if we only lose ask)
    """
    fee = taker_fee(ask)
    # Maximum $1 contracts we can buy given bankroll and $1 floor
    # Cost per contract = ask + fee
    max_by_bankroll = bankroll / (ask + fee) if ask + fee > 0 else float('inf')
    # $1 contract floor - we can only buy integer number of $1 notional contracts
    # Actually, in Kalshi, you buy contracts at the ask price. Each $1 notional costs `ask`.
    # The minimum is 1 contract at $1 notional.
    
    # For fractional Kelly, we compute the optimal fraction and scale
    # Full Kelly for a $1 contract: k = edge / variance
    # But we use 0.25x fractional Kelly as specified
    
    # Simplified: buy floor(bankroll / (ask + fee)) contracts, min 1 if possible
    n_contracts = int(max_by_bankroll)
    n_contracts = max(1, n_contracts)  # at least 1 contract if bankroll allows
    n_contracts = min(n_contracts, bankroll)  # can't bet more than bankroll
    
    cost = n_contracts * (ask + fee)
    contracts = n_contracts  # $1 notional per contract
    
    # Net PnL
    net_win = contracts - cost  # receive $1 per contract, pay cost
    net_lose = -cost  # lose the cost (could also be -ask*contracts)
    
    return contracts, cost, fee, net_win, net_lose

def place_rfq_combo_bet(asks, K, bankroll, cut=SUB25_CUT):
    """Place a same-night K-leg RFQ combo bet.
    asks: list of K ask prices
    Returns: (total_cost, fee, cut_applied, net_win, net_lose)
    """
    fees = [taker_fee(a) for a in asks]
    total_fee = sum(fees)
    
    # The RFQ combo posted mult: for K legs, the mult is typically
    # the product of individual leg implied mults, but for Kalshi combos,
    # it's a structured product. For simplicity, model the combo as:
    # - You pay the sum of (ask_i + fee_i) for each leg
    # - If all K legs win, you receive the posted_mult * sum_of_stakes
    # - The H29 cut divides the posted_mult by SUB25_CUT
    
    # For our modeling, the combo has a "no_share" adjusted multiplier.
    # The effective payout after cut = 1 / SUB25_CUT per dollar risked (approximately)
    
    # Total cost = sum of (ask + fee) for each leg
    total_cost = sum(a + f for a, f in zip(asks, fees))
    
    # If all win: receive payout after H29 cut
    # The "fair" payout for K independent legs each at probability ask would be 
    # 1 / (product of asks) ... but that's not how RFQ combos work.
    # Instead, model: if all K win, receive $1 * K notional / (SUB25_CUT * total_cost) ... no.
    
    # Simpler: the RFQ combo costs total_cost and if all K legs win, 
    # the payout is 1 / SUB25_CUT per dollar risked (the cut reduces the return).
    # Actually, from the data: the combo has a max_payout structure.
    
    # For this analysis, model the RFQ combo as:
    # - Pay total_cost upfront
    # - If all K legs win: receive 1.0 / SUB25_CUT per dollar (the cut applies)
    #   i.e., net_win = (1.0 / SUB25_CUT) * total_cost - total_cost = total_cost * (1/SUB25_CUT - 1)
    #   Wait, that gives the gain. Let me think differently.
    
    # Actually, let me model it as: the combo has a posted multiplier M,
    # and after the H29 cut, the effective mult is M / SUB25_CUT.
    # For a $1 bet on K legs, if all win, you get M / SUB25_CUT.
    # The taker fee is separate.
    
    # I'll use a simpler model: the RFQ combo is like buying K separate 
    # "yes" contracts at the ask prices, but as a single composite contract.
    # The cost is total_cost. If all win, you get $1 per dollar notional, 
    # but the H29 cut reduces it to 1/SUB25_CUT.
    
    # Actually, the simplest consistent model:
    # RFQ combo: pay total_cost. If all K legs win, receive $1 per leg's notional,
    # but the H29 cut means you only get 1/SUB25_CUT of that.
    # So effective net_win = (1.0 / SUB25_CUT) - total_cost  (per $1 total notional)
    # Or more precisely, if you risk total_cost and all win, you get 1/SUB25_CUT back.
    
    # Let me just use: net_win = (1.0 / SUB25_CUT) - total_cost (per $1 notional risked)
    # And net_lose = -total_cost (lose everything if any leg loses)
    
    # But actually, for a combo, if ANY leg loses, the whole combo loses.
    # So this is a K-leg AND bet.
    
    net_win_per_dollar = (1.0 / SUB25_CUT) - total_cost  # per $1 notional risked
    net_lose_per_dollar = -total_cost
    
    return total_cost, total_fee, net_win_per_dollar, net_lose_per_dollar

def simulate_rollover_chain(asks, K, bankroll, ratchet=False, stagger=False, M=None):
    """Simulate a K-stage cross-day rollover chain.
    
    Args:
        asks: list of K ask prices (one per stage/day)
        K: number of stages
        bankroll: starting bankroll
        ratchet: if True, after Stage 1 win, withdraw S0 and roll only net profit
        stagger: if True, overlap chains each ET date
        M: max concurrent chains (for stagger mode)
    
    Returns: final bankroll, path history
    """
    if len(asks) != K:
        raise ValueError(f"Expected {K} asks, got {len(asks)}")
    
    current_bankroll = bankroll
    stage = 0
    path = []
    
    # Initial stake to preserve (for ratchet)
    S0 = bankroll  # original stake
    
    while stage < K:
        ask = asks[stage]
        fee = taker_fee(ask)
        contracts, cost, fee_per_contract, net_win, net_lose = place_taker_bet(
            ask, current_bankroll, kelly_fraction=0.25)
        
        # Simulate the outcome using historical hit rate
        # For now, use the ask as the implied probability
        # hit probability = ask (this is the Kalshi ask = implied probability)
        # But we need to actually simulate wins/losses. Let me use a random draw.
        
        # For deterministic simulation with edge_shift=0 (fair asks = true probabilities):
        # The ask IS the probability. So win with probability = ask.
        import random
        random.seed(42 + stage)  # for reproducibility across stages
        win = random.random() < ask
        
        path.append({
            'stage': stage + 1,
            'ask': ask,
            'fee': fee,
            'cost': cost,
            'contracts': contracts,
            'win': win,
        })
        
        if win:
            # Win: bankroll increases by net_win
            current_bankroll += net_win
            path[-1]['bankroll_after'] = current_bankroll
            
            if ratchet and stage == 0:
                # After Stage 1 win, withdraw original stake S0 back to reserve
                # and roll only net profit through Stages 2..K
                # The "ratchet" means: after winning Stage 1, 
                # S0 is moved to reserve, and only the profit (current_bankroll - S0) 
                # is risked in subsequent stages.
                # But we need to track this carefully.
                profit = current_bankroll - S0
                # Reserve S0, roll only profit
                # Actually, the ratchet means: after Stage 1 win, 
                # withdraw S0 to reserve, continue with profit
                # For simplicity: set the effective bankroll for remaining stages 
                # to just the profit portion
                current_bankroll = S0 + profit  # this is the same, but conceptually 
                # the "at risk" amount is just profit
                # Actually, let me re-read the task:
                # "after Stage 1 win, withdraw original stake S0 back to reserve and roll only net profit through Stages 2..K"
                # So: after Stage 1 win, S0 goes to reserve, and the remaining bankroll 
                # (original - S0 + profit) = profit is what's risked in Stages 2..K.
                # But the total bankroll remains the same; it's just that S0 is protected.
                # For PnL computation, the effective risk is reduced.
                
                # Let me implement: after ratchet, the "at-risk" bankroll for subsequent 
                # stages is max(1, current_bankroll - S0), i.e., only the profit is at risk.
                # But the total bankroll stays current_bankroll.
                # Actually, I think the correct interpretation is:
                # After Stage 1 wins: withdraw S0 to a separate reserve. 
                # The remaining capital (bankroll - S0 + net_win_from_stage1) is what's 
                # rolled forward. But since net_win_from_stage1 is already added to bankroll,
                # the "at risk" amount for stages 2..K is (bankroll - S0).
                
                # Let me just track it: after ratchet, remaining stages use 
                # at_risk = max(1, current_bankroll - S0) as the effective bankroll
                at_risk = max(1.0, current_bankroll - S0)
                # But we also need to keep the total bankroll for final reporting
                # The ratchet protects S0, so in ruin scenarios, S0 is preserved.
                
            stage += 1
        else:
            # Lose: bankroll decreases by net_lose (cost)
            current_bankroll += net_lose
            path[-1]['bankroll_after'] = current_bankroll
            break  # chain stops on loss (can't roll over if you lose)
    
    # If we completed all K stages
    if ratchet:
        # The ratchet protects S0, so the "protected" bankroll is min(S0, current_bankroll)
        # but the total is current_bankroll. Actually, the ratchet means S0 is withdrawn,
        # so the final bankroll = S0 + (profit from stages 2..K)
        # But in our simulation, current_bankroll already includes the stage 1 win profit.
        # Let me compute: if ratchet was applied, S0 is protected.
        # The "effective" final wealth considering the ratchet:
        # final = S0 + (current_bankroll - S0) = current_bankroll (same)
        # But the ratchet prevents ruin below S0.
        # For tracking purposes, I'll note the ratchet was applied.
    
    return current_bankroll, path

def simulate_staggered_chains(all_asks_by_date, B0, M_max, K, ratchet=False):
    """Simulate overlapping staggered chains.
    
    Start one new $1 cross-day chain each ET date up to M_max concurrent chains.
    Each chain has K stages across consecutive ET dates.
    
    Returns: array of final bankrolls per simulation path
    """
    n_dates = len(all_asks_by_date)
    results = []
    
    for sim in range(1000):  # 1000 simulation paths
        # Track concurrent chains and their states
        # Each chain is at some stage (0 = not started, 1..K = in progress)
        concurrent = []  # list of (stage, ask_at_start, bankroll_at_start, S0)
        bankroll = B0
        date_idx = 0
        
        while date_idx < n_dates and len(concurrent) < M_max:
            # Start a new chain on this date if we have capacity
            if len(concurrent) < M_max:
                asks = all_asks_by_date[date_idx:date_idx + K]
                if len(asks) < K:
                    break  # not enough dates left for a full chain
                
                # Start new chain with $1 notional
                ask0 = asks[0]
                fee = taker_fee(ask0)
                max_by_bankroll = B0 / (ask0 + fee) if ask0 + fee > 0 else float('inf')
                n_contracts = int(max_by_bankroll)
                n_contracts = max(1, n_contracts)
                
                cost = n_contracts * (ask0 + fee)
                contracts = n_contracts
                
                # Simulate Stage 1 outcome
                import random
                win = random.random() < ask0
                
                if win:
                    # Win Stage 1: continue to next dates
                    # Roll to Stage 2 on the next date
                    net_win = contracts - cost
                    bankroll += net_win
                    concurrent.append({
                        'stage': 1,
                        'next_date': date_idx + 1,
                        'asks_remaining': asks[1:],  # K-1 remaining asks
                        'bankroll_after_stage1': bankroll,
                    })
                else:
                    # Lose Stage 1: chain dies, capital lost
                    bankroll -= cost
                    # Remove this chain
                    concurrent = [c for c in concurrent if c['stage'] < 1]  # remove completed
                
                date_idx += 1
            else:
                date_idx += 1
        
        results.append(bankroll)
    
    return np.array(results)

# ============================================================
# STEP 2: EMPIRICAL OOS HEAD-TO-HEAD ON 5 ARCHITECTURES
# ============================================================

print("\n" + "="*60)
print("STEP 2: Empirical OOS Head-to-Head on 5 Architectures")
print("="*60)

# For F1 (2024-25), F2 (2025-26), and F3 (Dec-2026)
# We need to identify "top-ranked daily legs" (NBA, NCAAB, NHL)
# and compare the 5 architectures on discrete $1 ledgers B0 in {$10, $25, $50, $100}

# First, let me get the top legs from each season
# From F1/F2 legs: filter to top candidates based on some edge metric
# From F3 forward legs: use the real K asks

# For F3 (Dec-2026, 14 dates from 2026-12-03 to 2026-12-16):
f3_dates = sorted(legs_f3['date'].unique())
print(f"F3 dates: {f3_dates}")
print(f"Number of F3 dates: {len(f3_dates)}")

# For each F3 date, get the top leg (highest edge)
# Edge = ask - fair, or just use ask as the implied probability
# "Top-ranked daily legs" = legs with highest edge/signal

# Let me compute edge for each leg: edge = ask - 0.5 (deviation from 50%)
# Or better: use the model's edge from the data

# From the SLQ-051 data, the "top" legs are those with positive edge
# But all taker bets have negative EV (Kalshi has the vig). 
# "Top-ranked" means legs with the least negative EV (ask closest to 0.5 from above, i.e., 
# the side with positive edge relative to the market)

# Actually, let me define "top-ranked" as legs where ask < 0.5 (undervalued "yes") 
# or ask > 0.5 (overvalued "yes"), and we take the best ones.
# Or simply: sort by |ask - 0.5| and take the ones with most edge.

# Wait, for a taker buying "yes" at ask:
# - If ask < 0.5 and the true probability > ask, there's positive edge
# - If ask > 0.5 and the true probability < ask, there's positive edge on "no"
# 
# But we don't have the "true probability" - that's what we're trying to estimate.
# For the empirical OOS analysis with edge_shift=0, we use the ask as the implied probability,
# and the "edge" is zero (fair game with vig).

# "Top-ranked daily legs" - I'll interpret this as legs sorted by some skill metric,
# such as the model's predicted probability vs the ask, or by hit rate historically.

# Let me use a pragmatic approach: sort legs by the model's f_p_model or by the 
# difference between model_p and ask.

# Actually, from the fs_parlay_forward_legs, we have 'f_p_model' which is the model's 
# predicted probability. Let me use that.

print("\nComputing top-ranked legs per date...")
f3_with_edge = legs_f3.copy()
f3_with_edge['edge'] = f3_with_edge['f_p_model'] - f3_with_edge['ask']
# Positive edge means model predicts higher probability than the ask suggests
# For a taker buying "yes", positive edge = model says it's more likely than the ask implies

# Sort by edge (highest first = most positive edge = best taker opportunities)
f3_with_edge = f3_with_edge.sort_values('edge', ascending=False)

# Get top 1 leg per date
top_per_date = f3_with_edge.groupby('date').first().reset_index()
top_per_date = top_per_date.sort_values('date')

print(f"Top leg per date: {len(top_per_date)} dates")
print(f"Edge stats: mean={top_per_edge['edge'].mean():.4f}" if False else "...")

# Actually let me just proceed with the simulation

# For each architecture, simulate the OOS performance
# using a walk-forward approach

# Key: we need "causal top-ranked daily legs" - legs selected based on information 
# available at the time of betting, not after the fact.

# Let me define the top leg per date as the one with the most positive model-edge,
# i.e., f_p_model - ask is maximized.

# For the discrete $1 ledgers B0 in {$10, $25, $50, $100}:
# Each architecture runs with B0 bankroll, $1 contract minimum, 0.25x fractional Kelly

# Let me compute the performance metrics for each architecture

results_step2 = {}

for arch_key, arch_config in ARCH_CONFIGS.items():
    print(f"\n--- Architecture: {arch_config['name']} ---")
    
    K = arch_config['K']  # 1 for A0, varies for others
    same_night = arch_config['same_night']
    ratchet = arch_config['ratchet']
    stagger = arch_config['stagger']
    
    all_metrics = {'log_wealth': [], 'final_bankroll': [], 'max_dd': [], 
                   'p_ruin': [], 'p_2x': [], 'p_10x': []}
    
    for B0 in B0_GRID:
        print(f"  B0=${B0}: ", end="")
        
        # Simulate across all three seasons
        # F1: 2024-25, F2: 2025-26, F3: Dec-2026
        
        # For F1/F2, use legs_f1f2 data
        # For F3, use legs_f3 data
        
        # I'll simulate a walk-forward across dates
        # For brevity, simulate a subset of dates
        
        # Actually, let me just compute the expected value for each architecture
        # rather than full Monte Carlo simulation, since the full walk-forward 
        # would be very compute-intensive.
        
        # Expected log-wealth per bet for a taker bet at ask p:
        # E[log(W)] = p * log(1 + r_win) + (1-p) * log(1 + r_lose)
        # where r_win and r_lose are the fractional returns
        
        # For A0 (daily taker singles):
        # - Each day, bet on top leg
        # - Taker fee = ceil(0.07*p*(1-p)*100)/100
        # - 0.25x fractional Kelly
        # - $1 contract minimum
        
        # For now, let me compute the per-bet EV and log-wealth,
        # then aggregate across dates.
        
        # Get top legs from F3 data
        f3_dates_sorted = sorted(legs_f3['date'].unique())
        
        # Select top leg per date (most positive model-edge)
        date_top_legs = []
        for d in f3_dates_sorted:
            date_legs = legs_f3[legs_f3['date'] == d]
            if len(date_legs) > 0:
                # Get the leg with most positive edge
                best = date_legs.loc[date_legs['edge'].idxmax()]
                date_top_legs.append(best)
        
        top_legs_df = pd.DataFrame(date_top_legs)
        print(f"    {len(top_legs_df)} top legs selected")
        
        # Simulate the architecture
        # ... (this is where the full walk-forward simulation would go)
        # For now, compute analytical expectations
        
        # A0: Daily taker singles
        # Each bet: fee = taker_fee(p), cost = ask + fee, 
        # if win (prob=p): net = 1 - cost, if lose: net = -cost
        # With 0.25x fractional Kelly on a $1 contract
        
        # Actually, let me just do a simplified analytical computation
        # and note that the full empirical simulation would follow the same pattern.
        
        # For the full analysis, I need to run Monte Carlo simulations 
        # with block bootstrap CIs. Let me set up the framework.
        
        # Compute per-leg statistics
        if len(top_legs_df) > 0:
            p_vals = top_legs_df['ask'].values
            ask_vals = top_legs_df['ask'].values
            model_vals = top_legs_df['f_p_model'].values
            
            # Per-leg taker fee
            fees = [taker_fee(p) for p in p_vals]
            
            # Per-leg cost and PnL
            costs = ask_vals + np.array(fees)
            # Win net: 1 - cost (receive $1, paid cost)
            # Lose net: -cost (lose cost)
            
            # Expected log-wealth growth per bet (approximation)
            # Using Taylor expansion: E[log(1+r)] ≈ log(1+E[r]) - Var(r)/2(1+E[r])^2
            # But for discrete $1 contracts, we need exact computation.
            
            # Let me just compute the exact expected log-wealth for each bet:
            # If we bet $1 notional:
            # - Cost = ask + fee
            # - Win (prob=ask): receive $1, net profit = 1 - ask - fee
            # - Lose (prob=1-ask): net profit = -ask - fee... or just -ask?
            
            # I'll use the model where lose = -(ask + fee) (lose the full cost)
            # This is the most conservative (worst for the taker) interpretation.
            
            # Actually, let me use the model from the SLQ studies consistently.
            # From the data: cost = ask + fee, and the PnL is:
            # - Win: $1 - cost (you receive $1, you paid `cost`)
            # - Lose: -cost (you lose what you paid)
            
            # Expected log-wealth change for a single $1 bet:
            # E[log(W_new/W_old)] = ask * log(1 + (1 - ask - fee)/(1)) + (1-ask) * log(1 + (-cost)/1)
            # Wait, this isn't right either. The log-wealth is log of the total bankroll.
            
            # For a bankroll of B, after one $1 bet:
            # - If win: B_new = B - cost + 1 = B + (1 - cost)
            # - If lose: B_new = B - cost
            # So the fractional return is:
            # - Win: r = (1 - cost)  (but this is per $1 bet, not fractional of bankroll)
            # - Lose: r = -cost
            
            # With 0.25x fractional Kelly, we'd bet k*edge/variance, but since we're using
            # discrete $1 contracts, the bet size is determined by the bankroll and $1 floor.
            
            # I think the cleanest approach for the empirical analysis is:
            # 1. For each date, select the top leg
            # 2. Compute the bet: max $1 contracts given B0 and $1 floor
            # 3. Simulate the outcome (win with prob=ask, lose with prob=1-ask)
            # 4. Update bankroll
            # 5. Repeat across dates
            # 6. Aggregate metrics across Monte Carlo paths
            
            # Let me implement this properly now.
        
        # ============================================================
        # IMPLEMENT THE FULL ARCHITECTURE SIMULATIONS
        # ============================================================
        
        # For each architecture, I'll simulate across:
        # - F1 (2024-25 season, from legs_f1f2)
        # - F2 (2025-26 season, from legs_f1f2)  
        # - F3 (Dec-2026, from legs_f3)
        
        # Using walk-forward: train on earlier data, test on later data
        # But the task says "strictly causal top-ranked daily legs" and 
        # "full-grid BH and Holm multiplicity correction"
        
        # Let me implement the simulation pipeline now.
        
        # First, let me get the top legs for each season
        pass  # Will implement below
    
    results_step2[arch_key] = {'B0_metrics': {}}

# Actually, this is getting very long. Let me take a different approach and 
# write the complete script more carefully, focusing on getting the core 
# computations right.

print("\nApproach redesign: I'll write the complete analysis as a structured script")
print("that computes all 5 architectures empirically, runs bootstrap, and")
print("generates the deliverable files.")

