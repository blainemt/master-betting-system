# Preregistration H29 / Sweep 22: E2 Combo RFQ Maker Cut OOS Confirmation & Structural Drivers (Dec 9–23, 2026)

- **Preregistered:** Wednesday, Dec 23, 2026 ~11:55 AM PT (America/Los_Angeles), BEFORE computing any subgroup maker cut, leg-type breakdown, or regression on Dec 9–23 fills.
- **Prior state:** Sweep 16b (`sweep16b_E2_oos_rescore_2026-12-08.md`) tested Edge Scout E2 on only n=9 Dec 8 fills and did **not** meet its OOS confirmation rule (median cut 1.14, 95% CI [0.92, 1.50]; every leg-count and leg-mix stratum had n < 8). Since Dec 9 01:10 AM PT (start of Bet Placer's 0.85 requote target), 110 post-rule fills across 39 distinct waves have been logged and graded in `research/execution_audit/2026-12-*.json`.
- **What was seen before freezing:** Only the aggregate stake-bucket and posted-multiple tables already published in `research/execution_audit/CUMULATIVE.md` (post-rule n=110, overall median fill/fair 0.605) and the JSON key schema of `2026-12-22.json`. Zero leg-count, leg-type, sport-mix, NO-share, PROT-share, live-vs-pregame, same-game-share, or regression results on Dec 9–23 have been computed or viewed.

## 1. Sample & Data Sources (Read-Only)
- **OOS sample:** Every credible post-rule fill (`rule == "post-rule"` and `credible == True`, i.e., `ts_pt >= 2026-12-09T01:10:00-08:00`) across `research/execution_audit/2026-12-*.json` (expected n = 110 fills, 39 waves, slates Dec 9–23, 2026).
- **Leg metadata join:** Joined 1-to-1 by `line` to `data/real_kalshi_combos.jsonl` to extract each fill's `legs` array (and `ticker`, `side`, side-specific ask `ask -> side_ask -> live_ask`, never `ask_at_place` on NO legs). Fills with missing or empty `legs` are retained in overall/multiple/live analyses and explicitly counted as `legs_missing` in leg-composition strata (never imputed).
- **Clustering unit:** `wave` = `(slate_date, source)` exactly as defined in `execution_audit.py`, so fills placed in the same script run on the same slate are resampled together in all cluster bootstraps (10,000 draws, fixed seed `20261223`).

## 2. Primary & Secondary Metrics (Fixed)
- **Primary maker cut (all-in, net of taker fee):**
  `cut = 1 / fill_fair_a = allin_price_pc / (1 / posted_mult)`
  - `cut = 1.00` means we paid exactly the product of side-specific leg asks after fees (0% maker cut).
  - `cut = 2.00` means we paid 2x the ask product (payout is 50% of ask-fair; EV at ask = `1/cut - 1 = -50%`).
  - `fill_fair_a >= 0.85` (Bet Placer's requote target) corresponds to `cut <= 1 / 0.85 = 1.1765`.
- **Pre-fee maker cut:** `cut_prefee = 1 / fill_fair_a_prefee`.
- **Implied per-leg maker drag (all-in):** `per_leg_drag = cut**(1 / n_legs) - 1` (percentage price markup compounded per leg, for fills with `n_legs >= 1`).
- **Implied EV at ask per $1 staked:** `ev_at_ask = fill_fair_a - 1 = 1/cut - 1` (exact under the null that individual legs hit at their side-specific ask).

## 3. Fixed Strata Definitions
1. **Leg count (`n_legs`):** `1–9`, `10–19`, `20–34`, `35+` (same bins as Sweep 16).
2. **Posted payout multiple (`posted_mult`):** `<25x`, `25–100x`, `100–300x`, `300–1000x`, `>=1000x`.
3. **Timing / live status (`is_live`):** `live` if `tag` or `source` matches `LIVE|live_snipe|INGAME` (case-insensitive), else `pregame`.
4. **Leg market mix (`prop_share`):** A leg is classified as `prop` if its ticker matches player-stat series (`PTS|REB|AST|3PT|BLK|STL|PR|PA|RA|PRA|GOAL|SOG|NHLPTS|TD|REC|RUSH|PASS|YDS|PROT`), and `gameline` if it matches game/spread/total/team-total (`GAME|SPREAD|TOTAL|TEAMTOTAL|ML`). Bins (matching Sweep 16): `gameline-heavy (<0.25)`, `mixed (0.25–0.75)`, `prop-heavy (>0.75)`.
5. **Side mix (`no_share`):** Fraction of legs with `side == "no"`. Bins: `<0.25`, `0.25–0.75`, `>0.75`.
6. **Protected YES share (`prot_share`):** Fraction of legs with `"PROT"` in ticker and `side == "yes"`. Bins: `0`, `(0, 0.50]`, `>0.50`.
7. **Sport mix:** Dominant sport `>= 0.80` (`NBA`, `NCAAB`, `NFL`, `NHL`, `OTHER`), else `mixed`.
8. **Same-game share (`sg_share`):** Fraction of legs whose game key (`ticker` middle event token) appears `>= 2` times in the combo. Bins: `0`, `(0, 0.30]`, `>0.30`.

Any OOS stratum with `n < 8` fills or `< 3` distinct waves is flagged **descriptive only (underpowered)**.

## 4. Preregistered Hypotheses & Decision Rules
- **H29-1 (E2 OOS Level Confirmation):** On Dec 9–23 post-rule fills, median all-in maker cut `> 1.0`.
  - **Pass ("E2 maker cut confirmed OOS"):** Wave-clustered 95% bootstrap CI lower bound for median `cut` is `> 1.00` (equivalently median `fill/fair` CI upper bound `< 1.00`).
- **H29-2 (Leg-Count / Multiple Scaling):** `log(cut)` increases with `log(n_legs)` and `log(posted_mult)`.
  - Tested via (a) wave-clustered OLS of `log(cut) ~ log(n_legs)` (plus Sweep 16's 2,000-draw permutation null shuffling fill multiples across combos, verifying observed slope lies outside the 95% null band), and (b) wave-clustered multivariate OLS: `log(cut) ~ log(n_legs) + log(posted_mult) + is_live + prop_share + no_share + prot_share + sg_share` on fills with logged legs.
- **H29-3 (NO-Share & Live-Leg Penalties):** Controlling for `log(n_legs)` and `log(posted_mult)`, test whether `no_share` (Scout #287-#290 hypothesis), `is_live`, `prop_share`, or `prot_share` has a wave-clustered 95% CI excluding 0.
- **H29-4 (Realized Settlement Check):** Across all settled Dec 9–23 fills, compare observed wins vs `sum(1 / posted_mult)` (expected wins at ask) vs `sum(allin_price_pc)` (expected wins at all-in fill price), total net P&L, and total EV given up vs ask product (`sum(stake_allin * (1 - fill_fair_a))`).

## 5. Actionable Execution Output
Report the empirical `share(fill_fair_a >= 0.85)` and median `cut` across the 2D grid of `(n_legs bin x posted_mult bin)` and `(pregame vs live)` to give Bet Placer a concrete, OOS-backed boundary on which combo structures can realistically clear the 0.85 requote target.
