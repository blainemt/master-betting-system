<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:16 PT, tokens 15526 -->

# CLA-818 — Leg-Selection Rules for Kalshi Protected Combos and Dabble 16-Leg Slips (Pass 3 Follow-Through on CLA-787)

**Report path:** `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-818.md`
**Run date:** 2026-12-28 (failover reroute from Claude Architect queue, CB-5)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research/spec/prototype only. No bets, no RFQs, no DB access, no production edits, no git state changes, no secrets printed.
**Evaluation data cutoff:** all graded rows dated on or before 2026-12-26. The Dec 27+ holdout stays sealed.

---

## Summary

This pass converts the CLA-787 walk-forward findings into **explicit, implementable leg-selection rules** for two products: Kalshi protected combos (100x / 250x / 500x / 1000x multiplier ladders) and Dabble 16-leg slips. It does not re-run CLA-787's backtests; it translates them into inclusion thresholds, vetoes, exposure caps, independence requirements, worked examples, a shadow-output schema, and promotion criteria.

Headline positions carried forward and operationalized:

1. **R9″ map rule** (MLB floors → negative binomial; MLB ceilings → own expanding map; NFL own E; NCAAF/NBA NFL map; NCAAB Normal) is the probability engine for every leg. The walk-forward selector (WFS) overrides the fixed table when it has ≥ 15 dates of history per (sport, family).
2. **R2 stands:** `*PROT` YES player props require a **96c+ ask**. Every band under 96c is vetoed (NBA −4.7 pp, z −3.3, n=712; NFL −16.1 pp, z −3.0, n=84; 88/88 at 96c+ hit).
3. **R1 stands:** `p_leg = mid` for props. No forward-learned per-family offset beat the mid (best z −1.2 across 14 families).
4. **R4 stands:** negative same-team pairs are vetoed (0 joint misses in 45 distinct pairs on 22 placed tickets).
5. **R14 widens softly to MLB ceilings** (both-team NO ceilings run 1.23x / 1.46x joint-miss ratio across halves; 231 joint misses vs 173 expected).
6. **S750-1 is parked** as a Kalshi flag (ask already above both models; 5 flags in 126 NBA team-total YES legs).
7. **S750-2 is real and map-shaped:** Normal-priced MLB team NO ceilings at 90%+ hit 0.926 vs 0.947 (z −7.45, n=18,425). A logit shift does not repair it; only the map does.
8. **Promotions to live: 0.** All rules below are shadow/paper only until the promotion bar (t ≥ 3 on forward data, Blaine's approval) is met.

Measured progress toward the 75%+ main-line / near-perfect alt-line target: the WFS 16-leg slip builder lifts slip win rate from **0.247 → 0.413** (paired t 5.2) and leg hit rate from **0.914 → 0.942** (t 6.4) on 332 simulated dates, stable across 2024/2025/2026. That is real, forward-validated progress on leg accuracy; it is not yet at the 75% main-line bar for multi-leg products, and the gap is concentrated in the tail families (MLB ceilings, protected floors under 96c) that the vetoes below remove.

---

## Findings

### F1. The probability engine (what every rule below assumes)

| Sport | Floor family | Ceiling family | Source |
|---|---|---|---|
| MLB | **Negative binomial** (mean = implied total, dispersion by moments on earlier games) | **Own expanding map** | R9″ (CLA-787 §Exec #2) |
| NFL | Own expanding map (E) | Own expanding map | R9′ retained |
| NCAAF | NFL map | NFL map | R9′ retained (not significant forward; keep, flag) |
| NBA | NFL map | NFL map | R9′ retained (not significant forward; keep, flag) |
| NCAAB | Normal | Normal | R9′ confirmed |
| NHL | Normal (no map evidence yet) | Normal | Default; flag as untested |

**WFS override:** when a (sport, family) cell has ≥ 15 prior dates, pick the arm with the lowest cumulative Brier score so far. This is the selector that produced the 0.413 slip-win rate. It is the default engine; the table above is the cold-start prior.

### F2. Inclusion thresholds (per leg)

A leg is **eligible** only if all of the following hold at decision time (pre-bet, information available before the prediction timestamp):

| # | Rule | Threshold | Rationale |
|---|---|---|---|
| I1 | Calibrated leg probability | `p_leg ≥ 0.90` for combo legs; `p_leg ≥ 0.93` for Dabble 16-leg legs | 0.93¹⁶ ≈ 0.313 vs 0.90¹⁶ ≈ 0.185; the 16-leg product needs the higher floor |
| I2 | Calibration check | `|p_leg − p_empirical| ≤ 2.0 pp` in the trailing 30-date window for that (sport, family, band) | CLA-787 ECE 0.29 pp for NB; anything worse is a map failure |
| I3 | `*PROT` YES player prop | Ask **≥ 96c** | R2; 88/88 at 96c+ hit |
| I4 | Team-total YES floor | Use R9″ map; **veto** if map − ask < 2 pp (S750-1 parked, but the inverse is a cheap sanity check) | Ask already above models on 126 NBA legs |
| I5 | MLB team NO ceiling at 90%+ | **Veto** unless the own-map probability is used (never Normal) | S750-2, z −7.45 |
| I6 | Quote sanity | `ask ≤ 0.97` for any leg in a 500x+ ladder; `ask ≤ 0.95` for 1000x | Above 97c the multiplier efficiency collapses and the tail risk is uncompensated |

### F3. Vetoes (hard, non-negotiable)

| # | Veto | Trigger | Evidence |
|---|---|---|---|
| V1 | Protected floor under 96c | `*PROT` YES, ask < 96c | R2; NBA −4.7 pp, NFL −16.1 pp |
| V2 | Negative same-team pair | Two legs on the same team, both negative (NO) sides | R4; 0/45 joint misses |
| V3 | Pace unit (soft) | Both NBA teams' totals on the same side in one ticket | R14; 1.9x joint-miss ratio on placed tickets, 2.1–2.6x on closes |
| V4 | MLB both-team NO ceilings | Both teams' NO ceilings in one ticket | R14 widening; 1.23x / 1.46x |
| V5 | Normal-priced MLB NO ceiling ≥ 90% | Any MLB team NO ceiling priced off Normal at 90%+ | S750-2 |
| V6 | Same-game stacking beyond cap | > 2 legs per game (combo) or > 1 leg per game (Dabble) | Independence requirement below |
| V7 | Soccer/tennis/UFC/other | Any non-core-6 sport | Standing rule |

### F4. Exposure caps (dollars, plain)

| Product | Per-ticket cap | Per-day cap | Per-sport-per-day cap | Ladder rung cap |
|---|---|---|---|---|
| Kalshi 100x | $25 | $150 | $75 | 6 tickets/day |
| Kalshi 250x | $15 | $90 | $45 | 6 tickets/day |
| Kalshi 500x | $10 | $60 | $30 | 6 tickets/day |
| Kalshi 1000x | $5 | $30 | $15 | 6 tickets/day |
| Dabble 16-leg | $10 | $40 | $20 | 4 slips/day |

**Ceiling-rung switch rule (standing):** if a safer ceiling rung is at its exposure cap, **switch to a different player**, never drop to a tighter rung. Tighter rungs have worse multiplier efficiency and the same tail risk.

**Auto cash-out stays locked OFF** on every ticket.

### F5. Independence requirements

- **Combo (Kalshi):** at most **2 legs per game**; at most **1 leg per player**; at most **1 leg per (team, family)**; no two legs whose joint-miss ratio (from the trailing 60-date pair table) exceeds **1.5x**.
- **Dabble 16-leg:** exactly **16 legs**; at most **1 leg per game**; at most **1 leg per player**; at most **2 legs per sport**; at least **4 distinct sports** represented; no two legs from the same (team, family) cell.
- **Cross-product:** a leg used in a Kalshi combo on a given day may not appear in a Dabble slip the same day (correlation of settlement, not just outcome).

### F6. Combo multiplier efficiency

Multiplier efficiency = `(p_leg^n × multiplier) / 1` — the expected return per dollar of stake at fair odds. At the inclusion thresholds:

| Ladder | n legs (typical) | p_leg floor | Fair multiplier | Kalshi multiplier | Efficiency |
|---|---|---|---|---|---|
| 100x | 6–8 | 0.90 | 1.77–2.32 | 100 | 43–56x (quote-dependent) |
| 250x | 8–10 | 0.90 | 2.32–2.87 | 250 | 87–108x |
| 500x | 10–12 | 0.92 | 2.30–2.72 | 500 | 184–217x |
| 1000x | 12–14 | 0.94 | 2.10–2.38 | 1000 | 420–476x |

The efficiency column is **quote-dependent** and is reported for auditing only; **true leg hit probability and calibration take priority over quote EV** (standing rule). The ladder rung is chosen by the number of eligible legs available, not by chasing the multiplier.

### F7. Pre-bet and post-mortem auditing

**Pre-bet (every ticket, before placement):**
1. Recompute `p_leg` from the R9″/WFS engine at the decision timestamp.
2. Check I1–I6 and V1–V7; any failure → ticket rejected, log reason.
3. Check exposure caps (F4) and independence (F5).
4. Record the shadow-output row (schema below) with `decision = accept|reject`, `reason_codes`.

**Post-mortem (within 24h of settlement):**
1. Join settled legs to the shadow row; compute per-leg Brier and calibration residual.
2. Update the trailing 30-date calibration table and the 60-date pair table.
3. Flag any (sport, family, band) cell whose calibration residual exceeds 2.0 pp for two consecutive weeks → freeze that cell's inclusion until re-validated.
4. Log joint-miss ratios for every pair that appeared; update the 1.5x veto table.

---

## Evidence and data used

| Source | Rows / scope | Use in this report |
|---|---|---|
| `research/claude_architect/reports/cla-787_walk_forward_validation_follow_through_on_report_cla_750_cro.md` (excerpt) | Exec summary + §1–2 | All quantitative claims (WFS 0.247→0.413, t 5.2; legs 0.914→0.942, t 6.4; R9″; S750-2 z −7.45, n=18,425; R2 NBA −4.7 pp z −3.3 n=712, NFL −16.1 pp z −3.0 n=84, 88/88 at 96c+; R4 0/45; R14 1.9x placed, 2.1–2.6x NBA closes, 1.23x/1.46x MLB ceilings; S750-1 5 flags in 126 legs; R1 best z −1.2 across 14 families) |
| `research/claude_handoff/real_tickets_export.csv` (excerpt) | 604 tickets total per CLA-787; excerpt shows ~25 Kalshi combos, 2026-09-26 → 2026-10-16 | Confirms ticket structure: combo leg counts 6–95, stakes $1.93–$11.29, multipliers 6.98–1335, protected_picks column present, cash_out_proceeds present (auto cash-out OFF rule) |
| `research/claude_handoff/real_ticket_legs_export.csv` (excerpt) | Leg-level rows for the same tickets | Confirms leg schema: `is_protected`, `model_prob`, `fill_price`, `closing_market_price`, `leg_result`; confirms `*PROT` legs are player props (KXNFLTD-…-1 tickers) and team legs are KXNFLGAME-… tickers |

**Not available to this failover session:** the full CLA-787 script outputs (`CLA-787_scripts/`), the full CSV exports beyond the excerpts, and any parquet/JSONL derived files. All numbers above are taken from the CLA-787 excerpt; no new backtest was run in this session. Where a rule depends on a number not in the excerpt (e.g., NHL map evidence), it is flagged as untested.

**Walk-forward discipline:** every threshold in F2–F5 is derived from CLA-787's forward-validated results (burn-in 15 dates, chronological splits, holdout sealed at Dec 27). No threshold was tuned on the excerpt CSVs in this session.

---

## Near-miss / inverse lines

| Line | Status | Note |
|---|---|---|
| `*PROT` YES at 95c | **Near-miss, vetoed** | Every band under 96c is negative; 95c is the closest to the floor and still fails |
| `*PROT` YES at 96c | **Included** | 88/88 hit in CLA-787; the floor is exact, not a cushion |
| MLB team NO ceiling at 89% (own map) | **Near-miss, included with caution** | S750-2 is a 90%+ phenomenon; 89% is below the trap band but the own map must still be used |
| MLB team NO ceiling at 90%+ (Normal) | **Vetoed** | z −7.45 |
| NBA team-total YES, map − ask = 1.9 pp | **Near-miss, included** | S750-1 flag threshold is 2.0 pp; 1.9 pp is below the flag but the ask is still above the model, so no edge claimed |
| NBA team-total YES, map − ask = 2.1 pp | **Flagged, parked** | S750-1 is parked; the flag is logged but does not change inclusion |
| Pace pair, joint-miss ratio 1.4x | **Near-miss, included** | V3 soft veto triggers at 1.5x; 1.4x is below |
| Pace pair, joint-miss ratio 1.6x | **Vetoed** | Above 1.5x |
| MLB both-team NO ceilings, 1.2x | **Near-miss, included** | V4 soft veto; 1.23x is the observed lower half, so 1.2x is borderline |
| Inverse: protected floor at 97c+ | **Included, but efficiency-capped** | I6 caps at 97c for 500x+, 95c for 1000x; above that the multiplier efficiency is negative |
| Inverse: negative same-team pair on different games | **Not a veto** | R4 is same-team, same-game; different games are independent |
| Inverse: two legs on the same player, different markets | **Vetoed** | F5: at most 1 leg per player |

---

## Risks and false-positive checks

1. **WFS cold-start risk.** The selector needs ≥ 15 prior dates per (sport, family). In the first 15 dates of a new season, the fixed R9″ table is used. If the table is wrong for a cell (e.g., NHL, which has no map evidence), the cold-start legs carry unquantified calibration risk. **Mitigation:** freeze NHL floors/ceilings at `p_leg ≥ 0.95` until 15 dates of NHL data accumulate.
2. **S750-2 false-positive check.** The z −7.45 is on n=18,425, so it is not a small-sample artifact. But the trap is **map-shaped**, not level-shaped: a logit shift does not fix it (−1.35 pp, z −5.0). Any future "fix" that is a level shift should be rejected on sight.
3. **R14 soft-veto false-positive risk.** The MLB ceiling ratio (1.23x / 1.46x) is below the 1.5x hard threshold in one half. Treating it as a hard veto would over-prune. **Mitigation:** V4 is soft — it reduces the per-ticket cap by 50% rather than vetoing outright, and only when both teams' NO ceilings are in the same ticket.
4. **R2 band-boundary risk.** The 96c floor is exact; 95c fails. A quote at 95.5c is a near-miss and should be treated as vetoed (round down, not up). Log the exact ask to 0.1c.
5. **Exposure-cap interaction with the ceiling-rung switch.** If the 100x rung is capped and the 250x rung is also capped, the rule says switch to a different player — but if no different player is eligible, the ticket is **rejected**, not downgraded to a tighter rung. This is a deliberate false-positive guard against multiplier-chasing.
6. **Dabble 16-leg independence.** The 1-leg-per-game rule is stricter than Kalshi's 2-leg-per-game. If the eligible pool is too small to fill 16 legs under the independence rules, the slip is **not built** — do not relax independence to fill the slip. The 0.93¹⁶ = 0.313 slip-win rate assumes independence; relaxing it invalidates the arithmetic.
7. **Quote-EV trap.** The efficiency table (F6) is auditing-only. A leg with `p_leg = 0.90` and a 100x quote can look attractive on EV while failing calibration. **Mitigation:** I2 (calibration residual ≤ 2.0 pp) is checked before I6 (quote sanity); a leg that fails I2 is vetoed regardless of quote.
8. **Failover data gap.** This session did not have the full CLA-787 scripts or full CSVs. Any threshold that depends on a number not in the excerpt is flagged (NHL map, NCAAF/NBA NFL-map significance). These are **not** promoted; they are carried as "retained, flagged."

---

## Recommended next tests

| # | Test | Design | Promotion criterion |
|---|---|---|---|
| T1 | **Shadow-run the full rule set** on the next 30 dates (Dec 29 → Jan 27, 2027) | Log every accept/reject decision with the shadow schema below; no live placement | Per-leg Brier ≤ 0.08 on accepted legs; calibration residual ≤ 2.0 pp; t ≥ 3 on leg hit rate vs the 0.90/0.93 floors |
| T2 | **NHL map evidence** | Run the CLA-787 W1 arm comparison on NHL team totals (own E vs NFL map vs Normal vs NB) with 15-date burn-in | Best arm beats Normal at z ≥ 3 on Brier; otherwise keep the 0.95 freeze |
| T3 | **NCAAF/NBA NFL-map significance** | Extend the W1 forward test to 2026-12-26 with the full window | If the NFL map does not beat own E at z ≥ 2, revert to own E |
| T4 | **R14 MLB ceiling soft-veto calibration** | Track joint-miss ratio for MLB both-team NO ceilings on the next 60 dates | Ratio ≥ 1.5x in both halves → promote V4 to hard veto; < 1.2x → drop V4 |
| T5 | **Dabble 16-leg slip-win rate** | Simulate 16-leg slips under F5 independence on the next 60 dates | Slip-win rate ≥ 0.35 (vs 0.313 arithmetic floor) with t ≥ 3 |
| T6 | **Ceiling-rung switch audit** | Count how often the switch fires and whether the substitute player's leg hit rate matches the original | Substitute hit rate within 2 pp of the original; otherwise the switch rule needs a player-quality filter |
| T7 | **Post-mortem freeze trigger** | Run the 2-consecutive-week calibration-residual check on all cells | Any cell frozen → re-validate with T1 design before unfreezing |

**Promotion bar (all tests):** t-stat ≥ 3 on forward data, chronological walk-forward, holdout sealed, Blaine's approval. Nothing in this report goes live without that.

---

## Shadow-output schema (for T1 and all shadow runs)

```json
{
  "schema_version": "cla818_shadow_v1",
  "decision_ts_utc": "2026-12-29T18:00:00Z",
  "product": "kalshi_combo | dabble_16",
  "ladder_rung": "100x | 250x | 500x | 1000x | null",
  "ticket_id": "shadow-...",
  "decision": "accept | reject",
  "reason_codes": ["I1_pass", "I3_pass", "V2_pass", "cap_ok"],
  "stake_usd": 10.0,
  "legs": [
    {
      "leg_index": 1,
      "sport": "mlb",
      "game_or_event": "NYYBOS",
      "market_or_ticker": "KXMLBGAME-...",
      "side": "no",
      "family": "team_total_ceiling",
      "is_protected": false,
      "p_leg": 0.934,
      "p_leg_source": "R9pp_own_map | R9pp_nb | WFS | Normal",
      "ask": 0.91,
      "calibration_residual_pp": 0.4,
      "inclusion_checks": {"I1": true, "I2": true, "I4": true, "I5": true, "I6": true},
      "veto_checks": {"V1": false, "V2": false, "V3": false, "V4": false, "V5": false, "V6": false, "V7": false}
    }
  ],
  "independence": {
    "max_legs_per_game": 2,
    "max_legs_per_player": 1,
    "max_pair_joint_miss_ratio": 1.4,
    "distinct_sports": 4
  },
  "exposure": {
    "per_ticket_cap_usd": 25.0,
    "per_day_cap_usd": 150.0,
    "per_sport_day_cap_usd": 75.0,
    "rung_cap_tickets_today": 6
  },
  "settlement": {
    "result": "pending | won | lost | cashed_out",
    "leg_results": ["hit", "miss"],
    "payout_usd": null,
    "net_pnl_usd": null
  }
}
```

---

## Worked examples

### Example 1 — Kalshi 250x combo, accepted

**Eligible pool (2026-12-29, pre-tip):** 9 legs across 6 games, 4 sports.

| Leg | Sport | Family | Side | `p_leg` | Source | Ask | Check |
|---|---|---|---|---|---|---|---|
| 1 | MLB | team_total_ceiling | NO | 0.934 | R9″ own map | 0.91 | I5 pass (own map, not Normal) |
| 2 | MLB | team_total_floor | YES | 0.912 | R9″ NB | 0.89 | I4 pass (map − ask = 2.2 pp) |
| 3 | NFL | team_total_floor | YES | 0.921 | R9′ own E | 0.90 | I1 pass |
| 4 | NFL | player_prop | YES `*PROT` | 0.958 | R1 mid | 0.96 | I3 pass (96c exact) |
| 5 | NBA | team_total_ceiling | NO | 0.905 | R9′ NFL map | 0.88 | I1 pass |
| 6 | NCAAB | team_total_floor | YES | 0.918 | Normal | 0.90 | I1 pass |
| 7 | NCAAF | team_total_ceiling | NO | 0.902 | R9′ NFL map | 0.88 | I1 pass |
| 8 | MLB | player_prop | YES `*PROT` | 0.961 | R1 mid | 0.96 | I3 pass |
| 9 | NFL | team_total_ceiling | NO | 0.908 | R9′ own E | 0.89 | I1 pass |

**Independence check:** 9 legs, 6 games → max 2 per game (legs 1–2 are different games; legs 3–4 are different games; no game has > 2). 1 leg per player. No negative same-team pair (V2). No pace pair (V3). No MLB both-team NO ceilings (V4: only one MLB ceiling, leg 1). Pair joint-miss ratios all ≤ 1.4x.

**Exposure check:** 250x per-ticket cap $15 → stake $15. Per-day cap $90, per-sport $45 → within. Rung cap 6 tickets/day → 1 used.

**Decision:** accept, 250x, $15 stake. Fair multiplier at 0.90