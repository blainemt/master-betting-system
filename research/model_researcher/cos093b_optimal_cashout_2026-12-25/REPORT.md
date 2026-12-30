# CoS-093B Report: Optimal Live Cash-Out Trigger (Paper-Only OOS Backtest)

- **Date:** 2026-12-25 (PT)
- **Author:** Model Researcher
- **Directive:** P0 `CoS-093B` (Blaine standing directive `t2947u`, commit `564116669`)
- **Preregistration:** `PREREG.md` committed prior to scoring at `7010b0942` (`sha256: fde761e753e23bb54e7d6a920aa1567b480a1cf29b5d4f802a4550a48c0b649a`)
- **Fee Alignment:** Aligned 100% to Bet Placer `CoS-093A` (`abac22f92`, `scripts/cashout_combo.py`): exact `$0.000000` residual across all 3 Dec 25 live Kalshi combo cash-out fills (`MZNGRATHN`, `PSPHSHSCH`, `E2I2NMAUR`).
- **Scope:** Paper-only OOS backtest + parameter-frozen pure-Python/JSON decision module (`0` live wiring, `0` orders, `0` DB writes).

---

## 1. Counterarguments & Caveats First (Blunt Assessment)

1. **Linear EV is ALWAYS negative when cashing out at a haircut (`HIGH` confidence):**
   - If live probabilities are calibrated (`p_true = p_live`), any cash-out below fair value (`C_net < p_rem * P`) strictly destroys expected dollars (`Delta_EV < 0`). In Track B1 (zero miscalibration, 5% bid haircut + exact Kalshi sell fee), `R3` sacrifices `-$23.25` EV at `W=$15`, `-$22.01` at `W=$50`, `-$10.72` at `W=$250`, `-$4.58` at `W=$558`, and `-$7.92` at `W=$1,000`.
   - This reconciles `FBQ-508` (killed because on single-game halftime totals where `P / W << 1`, `log(W)` is locally linear and paying a second Kalshi fee + spread destroys both EV and log-wealth) with multi-leg parlays where `P / W >> 1` (where the concavity of `log(W)` drives `CE_HOLD` far below `p_rem * P`).
2. **Track A historical win count is severely underpowered (`HIGH` confidence):**
   - Across `N=201` deduplicated live-tracked Kalshi parlays (`16` dates, `2026-12-08` to `2026-12-25`), `198` have known hold outcomes and only `1/198` won on a pure hold. Track A therefore has heavy hindsight bias in favor of cashing out. **All promotion decisions rely on Track B1 (martingale-consistent zero-miscalibration counterfactual, `M=2,000` paired worlds) rather than Track A.**
3. **Myopic single-step Kelly can trigger early when `P / W` is extreme (`HIGH` confidence — critical operational finding):**
   - On `D25W4_45_PROT` (`max_payout = $1,044.88`) at `W=$558`, myopic single-step `R3` triggers as soon as `p_live` crosses `~4%` (`C_net = $35.60`), because `C_net = $35.60 > CE_HOLD` already clears `+0.015` nats — sacrificing the multi-step option value of waiting for early games to finish (`p_live = 38%`, `$375.71`). That is why at `W=$250` on Track B1, `R4_STATIC_MULTIPLE_LOCK` (`10x` stake) waited longer and achieved a higher MC geometric ratio (`11.27x` vs `3.74x`) despite worse linear EV (`-$44.05` vs `-$10.72`) and a negative bootstrap lower bound (`[-0.011, +0.910]`).
   - Per preregistration rigor, we **do NOT post-hoc tune** `R3` after seeing the backtest. Instead, `R3` is frozen as `cos093b-v1.0.0` (strictly positive `Delta E[log W]` across every bankroll regime and haircut `0%..20%`), and we flag **multi-step continuation-value / minimum-progress gating** as the #1 v2 upgrade once Live Tracker logs real RFQ quote availability (note `CoS-093A`: 18/21 Dec 25 cash-out RFQs received 0 maker quotes, meaning early low-`p_live` RFQs often have no live liquidity anyway).
4. **Live RFQ liquidity is NOT guaranteed (`HIGH` confidence):**
   - `CoS-093A` verified that 18/21 Dec 25 cash-out RFQs received zero maker quotes and that accept -> execute takes `~3.55s`. The trigger rule can only act on an actual quoted `yes_bid_dollars` returned by `scripts/cashout_combo.py`.

---

## 2. Exact Kalshi Combo Exit Fee Verification (`HIGH` Confidence)

Aligned identically to Bet Placer `CoS-093A` (`abac22f92`, `scripts/cashout_combo.py`):
- `net_proceeds = floor_to_centicent(C * P_yes - 0.07 * C * P_yes * (1 - P_yes))`
- `fee_dollars = C * P_yes - net_proceeds`

| Dec 25 Ticket | Contracts (`C`) | `yes_bid` | Actual Fee | Formula Fee | Residual | Actual Net |
|---|---:|---:|---:|---:|---:|---:|
| `D25W4_45_PROT` (`MZNGRATHN`) | 1044.88 | $0.3760 | $17.160780 | $17.160780 | **$0.000000** | **$375.7141** |
| `D25W5_90PLUS` (`PSPHSHSCH`) | 166.66 | $0.4630 | $2.900580 | $2.900580 | **$0.000000** | **$74.2630** |
| `D25W4_45` (`E2I2NMAUR`) | 247.52 | $0.4200 | $4.220800 | $4.220800 | **$0.000000** | **$99.7376** |

---

## 3. OOS Backtest Results (`N=201` Deduplicated Kalshi Parlays, 16 Dates `2026-12-08..2026-12-25`)

### 3A. Track B1 — Zero Miscalibration (`p_true = p_live`, `h=5%` Bid Haircut, `B=2000` Date-Clustered CI, `M=2000` Paired MC Worlds)

| Bankroll `W` | Rule | Triggers `n` | `Delta E[log W]` (nats) | 95% Date-Clustered CI | Linear `Delta EV` ($) | Paired MC Geo-Mean Ratio vs HOLD | Max DD (Rule vs HOLD) |
|---:|---|---:|---:|---|---:|---:|---:|
| **$15** | `R1_EXACT_KELLY_LOG` | 51 | +6.1052 | [+2.877, +10.070] | -$22.80 | 1.964x | 99.9% vs 99.9% |
| **$15** | `R3_CONSERVATIVE_KELLY_VOL` | 53 | **+6.1164** | **[+2.882, +10.078]** | -$23.25 | **2.076x** | 99.9% vs 99.8% |
| **$15** | `R4_STATIC_MULTIPLE_LOCK` | 8 | +4.4981 | [+0.189, +12.081] | -$44.05 | 1.881x | 99.8% vs 99.8% |
| **$50** | `R1_EXACT_KELLY_LOG` | 25 | +1.4980 | [+0.590, +2.672] | -$21.51 | 7.096x | 99.5% vs 99.3% |
| **$50** | `R2_FRAC_KELLY_GAMMA05` | 25 | +1.4924 | [+0.574, +2.675] | -$20.78 | 5.725x | 99.5% vs 99.3% |
| **$50** | `R3_CONSERVATIVE_KELLY_VOL` | 26 | **+1.4951** | **[+0.586, +2.672]** | -$22.01 | **7.763x** | 99.4% vs 99.2% |
| **$50** | `R4_STATIC_MULTIPLE_LOCK` | 8 | +1.7756 | [0.000, +5.043] | -$44.05 | 4.523x | 99.5% vs 99.5% |
| **$250** | `R3_CONSERVATIVE_KELLY_VOL` | 4 | **+0.1040** | [0.000, +0.275] | -$10.72 | **3.739x** | **94.4% vs 96.0%** |
| **$250** | `R4_STATIC_MULTIPLE_LOCK` | 8 | +0.3043 | [-0.011, +0.910] | -$44.05 | 11.273x | 87.1% vs 92.7% |
| **$558** | `R3_CONSERVATIVE_KELLY_VOL` | 1 | **+0.0213** | [0.000, +0.064] | -$4.58 | **1.123x** | **62.1% vs 67.2%** |
| **$558** | `R4_STATIC_MULTIPLE_LOCK` | 8 | +0.0869 | [-0.009, +0.266] | -$44.05 | 1.228x | 46.3% vs 56.6% |
| **$1,000** | `R3_CONSERVATIVE_KELLY_VOL` | 1 | **+0.0124** | [0.000, +0.037] | -$7.92 | **1.032x** | **32.5% vs 37.6%** |
| **$1,000** | `R4_STATIC_MULTIPLE_LOCK` | 8 | +0.0249 | [-0.006, +0.082] | -$44.05 | 1.048x | 26.1% vs 32.0% |

### 3B. Haircut & Fee Stress Tests (Track B1 Zero Miscalibration, `R3`)
- **Haircut sweep at `W=$50`:** Strictly positive with 95% CI > 0 across EVERY haircut tested:
  - `0%`: `+1.6965 nats` `[+0.704, +3.038]` (`dEV=-$13.53`)
  - `5%`: `+1.4951 nats` `[+0.586, +2.672]` (`dEV=-$22.01`)
  - `10%`: `+1.3049 nats` `[+0.507, +2.383]` (`dEV=-$31.70`)
  - `15%`: `+1.2195 nats` `[+0.432, +2.237]` (`dEV=-$40.18`)
  - `20%`: `+1.0468 nats` `[+0.357, +1.931]` (`dEV=-$43.23`)
- **Per-contract ceil fee stress (`W=$50, h=5%`):** `R3` still gains `+0.5581 nats` `[+0.087, +1.375]`, `geoRatio = 1.120x` (vs `R4` negative CI low `-0.012`).
- **Track B2 (Empirical upper-tail overconfidence `p_true = 0.92 * p_live`, `h=5%`):** `R3` gains `+6.4299 nats` at `W=$15`, `+1.6372 nats` at `W=$50` (`7.67x` geo ratio), `+0.1221` at `W=$250` (`3.99x`), `+0.0245` at `W=$558` (`1.14x`), and cuts linear EV cost by ~70% (`-$1.37` at `W=$558`).
- **Track A (Realized Historical Replay, `n=198` known outcomes, `h=5%`):** `R3` realized `+8.807 nats` (`+$166.93`) at `W=$15`, `+3.070 nats` (`+$170.23`) at `W=$50`, `+0.330 nats` (`+$86.20`) at `W=$250`, `+0.062 nats` (`+$35.60`) at `W=$558`.

---

## 4. Exact Replay of Dec 25's 3 Cash-Outs (`R3_CONSERVATIVE_KELLY_VOL_PENALTY`)

Evaluated at exact Dec 25 actual Kalshi bids and `DEN@GSW` open legs (including `KXNBASTL` Derrick Jones Jr. 3+ steals NO & `KXNBA3PT` Cam Johnson 5+ NO, `n_volatile_open = 2`, `n_same_game_extra = 7`):

| Ticket | Actual Net | Linear EV Gap | `W=$8.28` (Dec 25 live cash) | `W=<redacted>` | `W=<redacted>` (Dec 26 cash) | `W=<redacted>` |
|---|---:|---:|---|---|---|---|
| `D25W4_45_PROT` (`MZNGRATHN`) | **$375.7141** | -$18.32 | **CASH_OUT** (`CE=$30.63`, `+2.289 nats`) | **CASH_OUT** (`+1.156 nats`) | **CASH_OUT** (`CE=$223.59`, `+0.178 nats`) | **CASH_OUT** (`+0.091 nats`) |
| `D25W4_45` (`E2I2NMAUR`) | **$99.7376** | +$6.39 | **CASH_OUT** (`CE=$16.48`, `+1.473 nats`) | **CASH_OUT** (`+0.527 nats`) | **CASH_OUT** (`CE=$69.41`, `+0.047 nats`) | **CASH_OUT** (`+0.024 nats`) |
| `D25W5_90PLUS` (`PSPHSHSCH`) | **$74.2630** | +$1.02 | **CASH_OUT** (`CE=$17.49`, `+1.164 nats`) | **CASH_OUT** (`+0.365 nats`) | **CASH_OUT** (`CE=$57.00`, `+0.028 nats`) | **HOLD** (`+0.014 < 0.015`) |

Notice how `R3` automatically adapts to bankroll scale: at Blaine's Dec 25 cash (`<redacted>`) and Dec 26 cash (`<redacted>`), all 3 tickets trigger `CASH_OUT`, saving **+$530.7960** before Derrick Jones Jr.'s 3rd steal busted all 3; at `W=$1,000`, the smallest ticket (`D25W5_90PLUS`, `$166.66` max payout) cleanly flips to `HOLD`.

---

## 5. Integration Spec for Live Tracker (`CoS-093C`) & Bet Placer (`CoS-093A`)

- **Module:** `research/model_researcher/cos093b_optimal_cashout_2026-12-25/cashout_trigger_rule.py` (pure Python stdlib, 0 external deps, 7/7 pytest passing)
- **Frozen Config:** `research/model_researcher/cos093b_optimal_cashout_2026-12-25/cashout_trigger_config.json` (`schema_version: cos093b-v1.0.0`, default `R3_CONSERVATIVE_KELLY_VOL_PENALTY`)
- **Call Signature:**
```python
from cashout_trigger_rule import evaluate_cashout, load_config

cfg = load_config()  # frozen R3_CONSERVATIVE_KELLY_VOL_PENALTY
decision = evaluate_cashout(
    bankroll_usd=current_liquid_cash_usd,     # e.g. 558.00
    stake_usd=ticket_stake_usd,               # e.g. 5.00
    max_payout_usd=ticket_contracts,          # e.g. 1044.88
    live_bid_usd=ticket_contracts * yes_bid,  # gross RFQ yes_bid_dollars * contracts
    remaining_legs=open_legs_list,            # [{'ticker': ..., 'game': ..., 'live_p': ...}, ...]
    config=cfg,
    p_rem_override=live_hit_pct / 100.0,      # optional: Live Tracker product of open-leg live probs
)
if decision.action == 'CASH_OUT':
    # Hand off to CoS-093A scripts/cashout_combo.py with min_net_proceeds = decision.ce_hold_usd
```
- **Confidence Levels:**
  - Exact Kalshi exit fee formula & Dec 25 replay: **HIGH**
  - Log-wealth dominance of `R3` over `HOLD` at `W <= $250` even with zero miscalibration: **HIGH**
  - Optimal multi-step timing (avoiding early low-`p_live` triggers at `W >= $250` when RFQ quotes exist): **MODERATE** (flagged for v2 once real RFQ quote depth is logged by `CoS-093C`).
