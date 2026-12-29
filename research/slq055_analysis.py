"""SLQ-055: Cross-Day Multi-Slate Rollover Chains vs Same-Night H29 RFQ Combos"""

import numpy as np
import pandas as pd
import json
import math
from pathlib import Path

# ============================================================
# CONFIGURATION & HARD LIMITS
# ============================================================

P_ARMS = [10.0, 25.0, 50.0, 100.0]  # B0 bankroll amounts
K_CHAINS = [2, 3, 4, 5]  # number of stages in rollover chain
M_STAGGER = [2, 3, 5]  # max concurrent staggered chains
SUB25_CUT_EMPirical = 1.0854387746785377  # from slq028
FEE_TAKER_RATE = 0.07  # taker fee formula rate

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def taker_fee(p):
    """Exact cent-rounded Kalshi taker fee: ceil(0.07 * p * (1-p) * 100) / 100"""
    return math.ceil(0.07 * p * (1 - p) * 100) / 100

def rfq_cut_equivalent():
    """H29 empirical sub-25x cut equivalent fee rate"""
    return 1.0 - 1.0 / SUB25_CUT_EMPirical

def compute_fee_vs_rfq_frontier():
    """Closed-form fee vs RFQ haircut frontier analysis"""
    p_leg_grid = np.arange(0.03, 0.98, 0.01)
    results = []
    
    cut_equiv = rfq_cut_equivalent()
    
    for p in p_leg_grid:
        for K in [2, 3, 4, 5]:
            fee = taker_fee(p)
            same_night_friction = fee + cut_equiv  # 1 fee + H29 cut equivalent
            cross_day_friction = K * fee  # K separate fees
            cross_day_beats = cross_day_friction < same_night_friction
            
            results.append({
                'p_leg': p,
                'K': K,
                'fee': fee,
                'cut_equiv': cut_equiv,
                'same_night_friction': same_night_friction,
                'cross_day_friction': cross_day_friction,
                'cross_day_beats_rfq': cross_day_beats,
            })
    
    return pd.DataFrame(results)

# ============================================================
# STEP 1: CLOSED-FORM FEE vs RFQ HAIRCUT FRONTIER
# ============================================================

print("\n" + "="*60)
print("STEP 1: Closed-Form Fee vs RFQ Haircut Frontier")
print("="*60)

df_step1 = compute_fee_vs_rfq_frontier()

for K in [2, 3, 4, 5]:
    subset = df_step1[df_step1['K'] == K]
    beats_count = int(subset['cross_day_beats_rfq'].sum())
    total_count = len(subset)
    # Find p threshold where cross-day starts beating
    beats = subset[subset['cross_day_beats_rfq']]
    not_beats = subset[~subset['cross_day_beats_rfq']]
    p_beats_min = float(beats['p_leg'].min()) if len(beats) > 0 else np.nan
    p_not_beats_max = float(not_beats['p_leg'].max()) if len(not_beats) > 0 else np.nan
    
    # Find the exact crossover p
    crossover_p = np.nan
    if len(beats) > 0 and len(not_beats) > 0:
        # The crossover is between p_not_beats_max and p_beats_min
        crossover_p = (p_beats_min + p_not_beats_max) / 2
    
    print(f"K={K}: cross-day beats RFQ on {beats_count}/{total_count} p-leg values")
    print(f"  -> Cross-day beats for p >= {p_beats_min:.2f}")
    print(f"  -> Same-night better for p <= {p_not_beats_max:.2f}")
    if not np.isnan(crossover_p):
        print(f"  -> Crossover at p ≈ {crossover_p:.2f}")
    print()

