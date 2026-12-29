# [BLOCKED — CLA-001 NO-GO GATE] SLQ-073 Deployable Spec — Live Combo Exit & Hedge Policy (K-1 Legs Won, 1 Leg Remaining)

> **DEPLOYMENT GATE (Added 2026-12-26 per Blindspots QA-2026-12-26-0750 `7d7b5291c` & Claude Architect `CLA-001_cashout_audit.md` `d338dc833`):**
> - **`H1` Live Cash-Out RFQ (`CoS-093A`):** **BLOCKED / NO-GO** for live execution until all `CLA-001` criticals are resolved (detached `ce_hold_usd` sale floor, R3 failing PREREG §5.2, and non-live kill switch). Do NOT route live RFQ cash-outs from Section 3 Step 4 until `CLA-001` signs off GO.
> - **`H2_Kelly` Single-Leg Opposite-Side NO Hedge:** **PAPER-ONLY / SHADOW** until independently audited for live orderbook execution, partial-fill slippage, and kill-switch wiring.
> - **Zero live wiring authorized by this spec.**


- **Source Study:** `SLQ-073` (`research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.md` & `.json`)
- **Target Consumers:** Bet Placer & Grok Bot (risk-management / live-position exit router; **NOT** a pre-tip betting-ROI signal)
- **Verdict:** `H2_SINGLE_LEG_HEDGE_BEATS_H1_RFQ_ON_TIGHT_BOOKS; H1_ONLY_WHEN_R_GT_RSTAR_AND_SINGLE_LEG_ILLIQUID_OR_LOW_PREM` (`EDGE=True` for exit/hedge log-wealth vs Hold `H0` under exact fees)
- **OOS Coverage:** 18 ET dates (`2026-12-03..2026-12-25`, `n_days >= 14` PASS), `n = 171,953` staggered-wave K-leg combos (`K in {2,3,4,6}`), 810 final games, 17,981 final tickers, full Dec-2026 F3 coverage gate PASS (24 ET dates / 66,491 valid settled ticker-sides; zero `translated_main_fair`; Nov 28-29 & DNP/void excluded). Realized final-leg win rate `0.3887` vs mean real two-sided fair `0.3876`.
- **Confidence:** **High** on exact fee/log-wealth algebra and tight-book (`spread <= 2c`) `H2_Kelly > H1 > H0` ordering at `r >= 0.50` (0/1,500 CoS-093B vectorization mismatches; $0.000000 CoS-093A fee residual on 3 live fills). **Moderate** on `spread > 5c` (`n=4,650`, 16 ET dates), `p_rem < 0.25` longshot regime, and live RFQ cash-out haircut `h_exit` (`n=5` live prod_ask-linked RFQ fills on disk).

---

## 1. Strongest Counterargument & Caveats (Read First)

1. **Destroys linear EV at every concentration `r`:** Cash-out and hedging are strictly negative expected-dollar-value operations (`H1` at `h=6%, tau=0.85`: `-0.02472 $/contract` vs `H0` at every `r`; `H2_Kelly`: `-0.00199 $/contract` at `r=0.10` to `-0.01511 $/contract` at `r=5.0`). This rule creates **log-wealth / bankroll-compounding edge** only when an open surviving ticket is large relative to current bankroll `W_t`. Never hedge small tickets (`r < 0.25`).
2. **Live Cash-Out RFQ haircut is sparsely observed (`n=5`):** F3 single-leg snapshots do not contain live combo RFQ bids. In `data/real_kalshi_combos.jsonl`, the 5 in-game prod_ask-linked RFQ fills span quote/fair ratios `0.58–1.92`. Therefore `h_exit <= 15%` in SLQ-073 is an optimistic tight-haircut benchmark, NOT a guaranteed quote floor — Bet Placer must always compare the **actual live RFQ net bid** against the **actual live opposite-side NO ask**.
3. **Bootstrap Holm resolution caveat:** `343/474` formal tests survive BH `q <= 0.05` (paired game-cluster & ET-date-cluster bootstrap, `B=2000`), while Holm `q <= 0.05 = 0` because `B=2000` floors minimum p-values at `1/2001 = 0.0005` (`474 * 0.0005 = 0.237 > 0.05`). Point CIs at `r >= 0.50` are tightly separated from zero (below).
4. **Wide-book longshot exception:** On `spread > 5c` (`n=4,650`, 16 ET dates, 49% having `p_rem < 0.25`), `H2_Kelly - H1` at `r=1.0, h=6%` is `-0.00280` nats (CI `[-0.01820, +0.01222]`) — a fixed `>5c` opposite-side spread on a low-`p_rem` longshot can exceed a 6% proportional RFQ cut.

---

## 2. Verified Out-of-Sample Numbers (Real Kalshi Asks, Exact Fees, Game-Clustered 95% CI)

### A. Paired `Delta E[log W]` per ticket (nats) vs Hold (`H0`)
| Concentration `r = P_pot / W_t` | `H1` (`tau=0.85, h=6%`) vs `H0` | `H1` (`h=15%`) vs `H0` | `H2_Kelly` (NO book) vs `H0` | Frozen CoS-093B (`h=6%`) vs `H0` |
|---:|---:|---:|---:|---:|
| `0.10` | `-0.00183 [-0.00255, -0.00107]` | `-0.00400 [-0.00472, -0.00325]` | `-0.00005 [-0.00020, +0.00011]` | `+0.00000` |
| `0.25` | `-0.00257 [-0.00426, -0.00081]` | `-0.00768 [-0.00936, -0.00592]` | `+0.00090 [-0.00002, +0.00184]` | `+0.00000` |
| `0.50` | `-0.00015 [-0.00318, +0.00306]` | `-0.00945 [-0.01248, -0.00625]` | **`+0.00543 [+0.00303, +0.00778]`** | `+0.00000` |
| `1.00` | `+0.01240 [+0.00720, +0.01788]` | `-0.00351 [-0.00872, +0.00198]` | **`+0.02157 [+0.01669, +0.02626]`** | `+0.00523 [+0.00286, +0.00777]` |
| `2.00` | `+0.04935 [+0.04104, +0.05801]` | `+0.02420 [+0.01589, +0.03289]` | **`+0.06404 [+0.05575, +0.07203]`** | `+0.02461 [+0.01906, +0.03067]` |
| `5.00` | `+0.16840 [+0.15429, +0.18253]` | `+0.12802 [+0.11417, +0.14216]` | **`+0.19249 [+0.17784, +0.20626]`** | `+0.08747 [+0.07657, +0.09937]` |

### B. `H2_Kelly` minus `H1` (`r=1.0, h=6%`) by Spread Band & `p_rem`
- `spread <= 2c` (`n=125,312`, 18 dates): **`+0.01172` nats**, CI `[+0.01034, +0.01305]`
- `spread 3-5c` (`n=41,991`, 18 dates): `+0.00285` nats, CI `[-0.00021, +0.00621]`
- `spread > 5c` (`n=4,650`, 16 dates): `-0.00280` nats, CI `[-0.01820, +0.01222]`
- By `p_rem`: `<0.25` (`+0.00223 [+0.00062, +0.00388]`), `0.25-0.50` (`+0.01537 [+0.01331, +0.01727]`), `0.50-0.75` (`+0.02266 [+0.01981, +0.02564]`), `>=0.75` (`+0.01498 [+0.01092, +0.01912]`).

---

## 3. Concrete Deployable Decision Rule (Bet Placer)

Given an open K-leg combo with `K-1` legs settled YES, 1 remaining leg with calibrated probability `p_rem` (real two-sided de-vigged midpoint or calibrated model), remaining gross payout `P_pot = C * $1.00`, current liquid bankroll `W_t`, and concentration `r = P_pot / W_t`:

1. **`r < 0.25` -> HOLD (`H0`).** Do not cash out or hedge; fee/haircut drag exceeds log-utility gain.
2. **`0.25 <= r < 0.50` -> HOLD (`H0`) by default** (optional `H2_Kelly` only if `spread <= 2c` and `p_rem in [0.25, 0.75]` where `Delta E[log W] > 0`).
3. **`r >= 0.50` -> Compute exact `H2_Kelly` opposite-side single-leg NO orderbook hedge FIRST:**
   - Read live opposite-side NO ask `q` and exact taker fee `fee(q) = ceil(0.07 * q * (1 - q) * 100) / 100`; all-in cost per NO contract is `c_no = q + fee(q)`.
   - Choose NO contract count `N_no` maximizing `p_rem * log(W_t + P_pot - N_no * c_no) + (1 - p_rem) * log(W_t + N_no * (1 - c_no))`, capped so `W_t + P_pot - N_no * c_no > 0` and `N_no * c_no <= 0.90 * W_t` (and available top-of-book depth).
   - Compute `Delta_H2 = E[log W(H2_Kelly)] - E[log W(H0)]`.
4. **Compare live Cash-Out RFQ (`H1`) ONLY if `spread > 2c` or `N_no` exceeds available single-leg depth:**
   - Request a live RFQ cash-out quote `g` (gross per contract), compute exact CoS-093A net proceeds `Net_H1 = floor_to_centicent(C * g - 0.07 * C * g * (1 - g))`, and `Delta_H1 = log(W_t + Net_H1) - E[log W(H0)]`.
   - **Route to `H1` iff `Delta_H1 > max(0, Delta_H2)`** (closed-form minimum `r*(p_rem, h_exit)` at `h=6%`: `0.45` for `p=0.25-0.35`, `0.60` for `p=0.50`, `0.81` for `p=0.65`, `1.10` for `p=0.75-0.85`, `8.97` for `p=0.95`).
   - Otherwise execute `H2_Kelly` on the single-leg NO orderbook (taker, never resting maker bids) if `Delta_H2 > 0`, else Hold `H0`.
5. **Follow-up queued:** `SLQ-077` extends this exact policy to `K-2` (two remaining legs across staggered ET tip waves).
