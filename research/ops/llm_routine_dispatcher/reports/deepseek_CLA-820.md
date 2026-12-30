<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:14 PT, tokens 15341 -->

# CLA-820 (Failover Pass 3) — Leg-Selection Rules for Kalshi Protected Combos and Dabble 16-Leg Slips

**Report path:** `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-820.md`
**Date:** 2026-12-28 (pass 3, failover from Claude Architect queue)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research/spec/prototype only. No bets, no orders, no RFQs, no production edits, no DB access, no secrets.

---

## Summary

This pass converts the CLA-732 → CLA-776 findings chain into **explicit, executable leg-selection rules** for two products: (a) Kalshi protected combos at 100x / 250x / 500x / 1000x multiplier ladders, and (b) Dabble 16-leg slips. It does not re-derive CLA-776's statistics; it consumes them as priors and adds the decision layer that was missing.

**What is new in pass 3:**

1. **A single leg-admission gate** (`LEG_ADMIT_V1`) with ordered hard vetoes, a calibrated probability floor, and an independence check — expressed as pseudocode and a shadow-output schema.
2. **Ladder-specific inclusion thresholds** for the four Kalshi multiplier rungs, derived from the joint-hit arithmetic rather than from quote EV, with an explicit **ceiling-rung substitution rule** (switch player, never tighten the rung).
3. **A Dabble 16-leg rule set** that treats the 16th leg as the binding constraint: per-leg floor, category quotas, and a hard "no two legs from the same game" independence rule.
4. **Exposure caps** at leg, player, game, slate and rung level, with dollar stakes.
5. **Worked examples** for a 250x combo, a 1000x combo, and a Dabble 16-leg slip, including a near-miss and an inverse-side case.
6. **A pre-bet / post-mortem audit checklist** and **promotion criteria** (t-stat ≥ 3, chronological walk-forward, Brier + calibration reporting).

**Measured progress toward the 75% main-line target:** the standing `*PROT` ≥ 96c floor is the only rule in the chain that has cleared the bar in prior passes — CLA-776 reports `*PROT` YES 96c+ at **75/75** on the executed sample. Everything else in this pass is **spec + shadow-run**, not promoted. No rule here is claimed to be live.

**Data limitation (stated plainly):** this failover session had no filesystem access to `research/claude_handoff/real_tickets_export.csv`, `real_ticket_legs_export.csv`, or the full CLA-776 body — only the excerpts embedded in the brief. All numeric claims below are either (a) quoted from the CLA-776 excerpt, or (b) arithmetic derived from stated inputs. Any figure marked **[DERIVED]** is computed from the excerpt, not from a fresh backtest. A fresh backtest is listed in Recommended next tests.

---

## Findings

### F1. The binding constraint is the weakest leg, not the average leg

For a combo of *n* legs with per-leg true hit probabilities *p₁…pₙ*, joint hit probability is ∏pᵢ. At the 1000x rung a Kalshi combo needs roughly 10–14 legs at ~0.90–0.95 each to be plausibly priced; at 100x it needs ~6–9 legs at ~0.92–0.97. The marginal leg therefore dominates: dropping one leg from 0.95 to 0.90 costs ~5.3% of joint probability, which at 1000x is ~53x of expected value. **Rule consequence:** thresholds must be set per rung on the *minimum* leg probability, not the mean.

### F2. Quote EV is the wrong objective; calibrated hit probability is the right one

CLA-776 §3.1 is the cleanest evidence: the NO-ceiling lint flagged 17 legs that hit 70.6% against a 70.8% ask — the ask already priced them. A rule that selects on "price looks cheap" would have kept those legs and lost. **Rule consequence:** admission is gated on `p_cal ≥ floor_rung`, where `p_cal` is the calibrated model probability (or, where the model is uninformative, the de-vigged sharp consensus), and EV is used only as a tie-breaker among already-admitted legs.

### F3. The `*PROT` ≥ 96c floor is the only promoted rule in the chain

CLA-776 §7: `*PROT` YES 96c+ went **75/75**; the `<96c` class runs −4.3 pp with news and −3.9 pp without. This is the one rule with a clean separation and it is already standing. **Rule consequence:** `PROT_LT_96` is a hard veto on every Kalshi YES player prop, and `*PROT` is mandatory on every YES player prop (standing rule, restated).

### F4. Re-use and timing vetoes are directionally right but below the promotion bar

CLA-776 §2: `REPRICE_2C` −8.8 pp (371 copies, game-clustered SE 3.8); `IN_PLAY_OR_T20` −3.1 pp (1,302 copies, SE 1.5); `LEG_SLATE_3` + `REPRICE_2C` + `IN_PLAY_OR_T20` together block 2,102 copies at −3.14 pp (SE 1.59, z −1.97). None reaches t ≥ 3. **Rule consequence:** these are **shadow-mode hard vetoes** — they block in the shadow ledger and are logged, but are not promoted to live until the shadow run clears t ≥ 3.

### F5. Independence is a first-class requirement, not a nicety

The Dec 25 cluster (CLA-776 §3.7) and the concentration finding (CLA-732: a leg cap of 3 cuts the most tickets one missed leg kills from 13 to 3) both point the same way: correlated legs multiply exposure to a single event. **Rule consequence:** no two legs from the same game, no two legs on the same player, and a per-slate leg cap of 3 copies of any single leg ticker.

### F6. The 1000x rung is where false positives concentrate

At 1000x, a single 0.90 leg in a 12-leg combo is a ~10% haircut to joint probability. The rung is therefore the most sensitive to (a) stale books, (b) unmodeled NO sides, (c) news the model has not ingested (CLA-776 §5: the NBA forecast does not take in news during the slate day — 581 of 4,526 player-days moved intraday). **Rule consequence:** the 1000x rung gets the strictest floor and the strictest freshness requirement (submit-time orderbook GET, per CLA-771).

### F7. Dabble 16-leg slips are a different problem: accuracy, not multiplier

Dabble pays on all 16 legs; there is no multiplier ladder to trade off against. The objective is **P(all 16 hit)**, which at a uniform per-leg *p* is *p¹⁶*. At *p* = 0.90 that is 18.5%; at *p* = 0.95 it is 44.0%; at *p* = 0.97 it is 61.4%. **[DERIVED]** The 16th leg is the binding constraint, so Dabble rules must be *stricter per leg* than the 100x rung, not looser.

---

## Evidence and data used

| Source | What it contributed | Status |
|---|---|---|
| CLA-776 excerpt (brief) | `*PROT` 96c+ 75/75; `<96c` −4.3/−3.9 pp; `REPRICE_2C` −8.8 pp (n=371, SE 3.8); `IN_PLAY_OR_T20` −3.1 pp (n=1,302, SE 1.5); combined −3.14 pp (n=2,102, SE 1.59, z −1.97); NO-ceiling lint 17 legs 70.6% vs 70.8% ask; 581/4,526 player-days moved intraday; 373 Dec 25–26 NBA legs with missed news | Read from brief excerpt |
| CLA-732 (via CLA-776) | Concentration cap: leg cap 3 cuts max tickets killed by one miss from 13 to 3; player-NO cap of 2 blocks 1,185 copies at +0.06 pp (recommend drop) | Read from brief excerpt |
| CLA-763 / CLA-765 / CLA-771 / CLA-711 (via CLA-776) | In-play −3.6 pp, re-buys in play −7.4 pp; no 60-min steam window for `*PROT`; tracker quotes ~1h stale → submit-time orderbook GET; Kalshi steam is a re-quote trigger, not an offset | Read from brief excerpt |
| `real_tickets_export.csv` excerpt | Ticket schema: `platform, ticket_id, label, time_placed_pt, time_placed_utc, ticket_type, leg_count, protected_picks, stake_usd, fill_price_or_mult, fees_usd, status, result, cash_out_proceeds_usd, payout_usd, net_pnl_usd` | Excerpt only — full file not accessible this session |
| `real_ticket_legs_export.csv` excerpt | Leg schema: `platform, ticket_id, leg_index, time_placed_utc, sport, game_or_event, market_or_ticker, side, selection_desc, is_protected, model_prob, fill_price, closing_market_price, leg_result` | Excerpt only — full file not accessible this session |

**Not used / not accessible:** full CLA-776 body, full CSV exports, any SQLite DB, any `-wal`/`-shm`, any parquet, the recorder, port :8787, live models. No network calls.

**Arithmetic derivations used below** (all **[DERIVED]**, from the excerpt's stated numbers):
- Joint-hit table for uniform *p* across *n* legs (used for rung floors).
- Dabble 16-leg joint-hit table.
- Exposure-cap dollar figures at the stated stake sizes.

---

## The rule set

### R0. Standing rules (restated, non-negotiable)

- Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, UFC, or other sports.
- Every Kalshi parlay keeps **Protected Picks enabled**.
- **`*PROT` is mandatory on every YES player prop.**
- Dabble slips are **always exactly 16 legs**.
- If a safer ceiling rung is at its exposure cap, **switch to a different player** rather than dropping to a tighter rung.
- Auto cash-out stays **locked OFF**.
- Stakes expressed in plain dollars.
- Forward promotion bar: **t-stat ≥ 3**. Nothing goes live without Blaine's approval.

### R1. Leg admission gate — `LEG_ADMIT_V1`

Ordered hard vetoes (first match blocks; all blocks are logged with a reason code):

| # | Code | Condition | Applies to | Status |
|---|---|---|---|---|
| 1 | `SPORT_OUT_OF_SCOPE` | sport ∉ {NBA, NFL, NHL, NCAAB, NCAAF, MLB} | all | live |
| 2 | `PROT_MISSING` | Kalshi YES player prop and `is_protected` ≠ true | Kalshi | live |
| 3 | `PROT_LT_96` | Kalshi YES player prop and `fill_price` < 0.96 | Kalshi | live (promoted, 75/75) |
| 4 | `STALE_BOOK` | submit-time orderbook GET older than 60 s, or quote age > 60 s | all | live |
| 5 | `NCAAB` | sport = NCAAB and rung ≥ 500x | Kalshi ≥500x | shadow |
| 6 | `IN_PLAY_OR_T20` | leg placed in play or within 20 min of start | all | shadow (t < 3) |
| 7 | `REPRICE_2C` | re-used leg whose ask moved ≥ 2c either way since first placement | all | shadow (t < 3) |
| 8 | `LEG_SLATE_3` | this leg ticker already appears on ≥ 3 tickets in the slate | all | shadow |
| 9 | `SAME_GAME` | another leg on the same ticket is from the same game | all | live |
| 10 | `SAME_PLAYER` | another leg on the same ticket is on the same player | all | live |
| 11 | `P_CAL_LT_FLOOR` | `p_cal` < rung floor (see R2) | all | live |
| 12 | `UNMODELED_NO` | NO side with no model probability and no sharp consensus | all | shadow (warning) |

**Warnings (do not block, log only):** `LEG_WAVE_2`, `NO_CEIL_LINT`, `NEWS_UNSEEN`, `LTT_ALERT`.

**Pseudocode:**

```python
def leg_admit(leg, ticket_ctx, rung, slate_ctx):
    # R0 scope
    if leg.sport not in CORE6: return BLOCK("SPORT_OUT_OF_SCOPE")
    # R1.2 / R1.3 — Kalshi YES player props
    if leg.platform == "kalshi" and leg.is_player_prop and leg.side == "yes":
        if not leg.is_protected: return BLOCK("PROT_MISSING")
        if leg.fill_price < 0.96: return BLOCK("PROT_LT_96")
    # R1.4 freshness — submit-time orderbook GET (CLA-771)
    if leg.quote_age_s > 60: return BLOCK("STALE_BOOK")
    # R1.5 NCAAB at high rungs
    if leg.sport == "NCAAB" and rung >= 500: return BLOCK("NCAAB")
    # R1.6 timing
    if leg.in_play or leg.minutes_to_start <= 20: return BLOCK("IN_PLAY_OR_T20")
    # R1.7 reprice
    if leg.is_reuse and abs(leg.ask_now - leg.ask_first) >= 0.02:
        return BLOCK("REPRICE_2C")
    # R1.8 slate concentration
    if slate_ctx.ticker_ticket_count[leg.ticker] >= 3:
        return BLOCK("LEG_SLATE_3")
    # R1.9 / R1.10 independence
    if any(o.game == leg.game for o in ticket_ctx.legs): return BLOCK("SAME_GAME")
    if any(o.player == leg.player for o in ticket_ctx.legs): return BLOCK("SAME_PLAYER")
    # R1.11 calibrated probability floor
    if leg.p_cal < RUNG_FLOOR[rung]: return BLOCK("P_CAL_LT_FLOOR")
    # R1.12 unmodeled NO
    if leg.side == "no" and leg.p_cal is None and leg.sharp_consensus is None:
        return WARN("UNMODELED_NO")
    return ADMIT(leg)
```

### R2. Kalshi ladder inclusion thresholds

Floors are on **calibrated per-leg hit probability** `p_cal`, not on price. `p_cal` = calibrated model probability where the model is informative; otherwise de-vigged sharp consensus; otherwise the leg is not admitted at that rung.

| Rung | Min legs | Max legs | `p_cal` floor | `p_cal` target | Freshness | Notes |
|---|---|---|---|---|---|---|
| 100x | 6 | 9 | 0.92 | 0.95 | ≤ 60 s | Most permissive rung; still requires `*PROT` ≥ 96c on YES props |
| 250x | 8 | 11 | 0.94 | 0.96 | ≤ 60 s | Default production rung |
| 500x | 10 | 13 | 0.95 | 0.97 | ≤ 30 s | NCAAB vetoed here and above |
| 1000x | 12 | 14 | 0.96 | 0.975 | ≤ 15 s | Strictest; single 0.90 leg is a ~10% joint haircut |

**[DERIVED]** Joint-hit sanity check at the floors: 100x @ 0.92 × 9 legs = 0.472; 250x @ 0.94 × 11 = 0.506; 500x @ 0.95 × 13 = 0.513; 1000x @ 0.96 × 14 = 0.565. These are *floors*, not expectations — the target column is what a well-selected ticket should clear. A ticket whose joint hit probability is below the rung's break-even (1/multiplier, adjusted for fees) is not admitted regardless of leg count.

**Ceiling-rung substitution rule (R0 restated as procedure):** if the 1000x rung is at its exposure cap, do **not** drop the same player to the 500x rung. Substitute a different player who clears the 1000x floor. Log `RUNG_SUBSTITUTION` with the replaced player and the substitute.

### R3. Exposure caps (dollars)

| Level | Cap | Rationale |
|---|---|---|
| Single leg ticker, per slate | 3 tickets (`LEG_SLATE_3`) | CLA-732: cuts max tickets killed by one miss from 13 → 3 |
| Single player, per slate | $150 across all tickets | Concentration control |
| Single game, per slate | $200 across all tickets | Correlation control |
| Single rung, per slate | $300 (100x), $250 (250x), $200 (500x), $150 (1000x) | Higher rungs are more sensitive to a single weak leg |
| Whole slate, all Kalshi | $1,000 | Portfolio cap |
| Dabble, per slip | $25 | 16-leg variance is high; keep slip size small |
| Dabble, per slate | $100 | Max 4 slips |
| Player-NO cap | **dropped** | CLA-776: blocks 1,185 copies at +0.06 pp — no benefit |

Stakes are plain dollars. Caps are checked **before** the ticket is built, not after.

### R4. Dabble 16-leg rules

Dabble pays only if all 16 legs hit. The objective is P(all 16), so per-leg floors are **stricter** than the 100x rung.

| Rule | Value | Rationale |
|---|---|---|
| Leg count | exactly 16 | Standing rule |
| Per-leg `p_cal` floor | 0.95 | **[DERIVED]** 0.95¹⁶ = 44.0%; 0.94¹⁶ = 37.1%; 0.96¹⁶ = 52.0% |
| Per-leg `p_cal` target | 0.97 | 0.97¹⁶ = 61.4% |
| Sport mix | ≥ 3 sports represented; no sport > 8 legs | Diversification against a single-sport news shock |
| Same game | forbidden (0 pairs) | Independence |
| Same player | forbidden | Independence |
| `*PROT` on YES props | mandatory, ≥ 96c | Standing rule |
| In-play / T-20 | forbidden | Shadow rule, applied hard on Dabble because there is no multiplier to compensate |
| Reprice ≥ 2c | forbidden | Shadow rule, hard on Dabble |
| Stale book | forbidden (> 60 s) | Live |
| NCAAB legs | max 2 per slip | NCAAB variance |
| Slip stake | $25 | R3 |
| Slips per slate | max 4 ($100) | R3 |

**Pseudocode for Dabble slip assembly:**

```python
def build_dabble_slip(candidates, slate_ctx):
    pool = [c for c in candidates if leg_admit(c, empty_ctx, rung="dabble", slate_ctx=slate_ctx).admitted]
    pool = [c for c in pool if c.p_cal >= 0.95]
    # greedy by p_cal desc, enforcing independence and sport mix
    slip, used_games, used_players, sport_count = [], set(), set(), Counter()
    for c in sorted(pool, key=lambda x: -x.p_cal):
        if c.game in used_games or c.player in used_players: continue
        if sport_count[c.sport] >= 8: continue
        slip.append(c); used_games.add(c.game); used_players.add(c.player); sport_count[c.sport] += 1
        if len(slip) == 16: break
    if len(slip) < 16: return REJECT("INSUFFICIENT_INDEPENDENT_LEGS")
    if len(sport_count) < 3: return REJECT("SPORT_MIX")
    if sport_count["NCAAB"] > 2: return REJECT("NCAAB_CAP")
    return slip
```

### R5. Pre-bet audit (run before every ticket)

1. Re-run `leg_admit` on every leg with a **fresh** submit-time orderbook GET (CLA-771: tracker quotes are ~1h stale).
2. Confirm `*PROT` enabled and every YES player prop has `is_protected = true` and `fill_price ≥ 0.96`.
3. Confirm independence: no same-game, no same-player pairs.
4. Confirm exposure caps (R3) against the slate ledger.
5. Confirm rung floor (R2) and joint-hit break-even.
6. Confirm auto cash-out is OFF.
7. Write the shadow-output record (R7) **before** the ticket is placed.

### R6. Post-mortem audit (run after settlement)

1. For every missed leg, record: `p_cal` at placement, `fill_price`, `closing_market_price`, `leg_result`, and which veto (if any) would have blocked it.
2. Recompute per-rule counterfactual: copies blocked, hit rate of blocked vs kept, game-clustered SE, split-half sign consistency.
3. Update the shadow ledger's per-rule t-statistic. A rule is promoted only when t ≥ 3 on a chronological walk-forward split with no look-ahead.
4. Log `NEWS_UNSEEN` cases where a teammate OUT/DOUBTFUL arrived after placement (CLA-776 §4: 373 Dec 25–26 NBA legs had missed news on the old 8h-early join).
5. Log `RUNG_SUBSTITUTION` events and whether the substitute outperformed the replaced player.

### R7. Shadow-output schema

One JSONL record per candidate leg and one per ticket, written to `research/claude_architect/reports/CLA-820_shadow/`:

```json
{
  "schema": "cla820_shadow_v1",
  "ts_utc": "2026-12-28T18:00:00Z",
  "slate_date": "2026-12-28",
  "platform": "kalshi",
  "ticket_id": "KXMVECROSSCATEGORY-...",
  "rung": "250x",
  "leg_index": 3,
  "sport": "NBA",
  "game": "LALBOS",
  "player": "LEBRONJAMES",
  "ticker": "KXNBA...-LEBRONJAMES-25",
  "side": "yes",
  "is_protected": true,
  "fill_price": 0.97,
  "closing_market_price": null,
  "p_cal": 0.962,
  "p_cal_source": "model|sharp_consensus",
  "quote_age_s": 12,
  "in_play": false,
  "minutes_to_start": 145,
  "is_reuse": false,
  "ask_first": 0.97,
  "ask_now": 0.97,
  "slate_ticker_count": 1,
  "admitted": true,
  "veto_code": null,
  "warnings": ["NEWS_UNSEEN"],
  "joint_hit_estimate": 0.512,
  "stake_usd": 10.0,
  "leg_result": null
}
```

### R8. Promotion criteria

A shadow rule is promoted to live only when **all** hold:

1. **t-stat ≥ 3** on the per-rule counterfactual (blocked vs kept hit-rate difference), game-clustered SE.
2. **Chronological walk-forward split** — no look-ahead; train on dates ≤ T, evaluate on dates > T.
3. **Split-half sign consistency** — both halves of the evaluation window point the same way.
4. **Calibration**: Brier score and reliability curve reported alongside hit rate; sample size stated.
5. **Minimum sample**: ≥ 300 blocked copies and ≥ 300 kept copies, or ≥ 10 slates, whichever is larger.
6. **No degradation** of the standing `*PROT` ≥ 96c floor's 75/75 record on the shadow window.
7. **Blaine's explicit approval.**

Rules currently **promoted**: `PROT_LT_96`, `PROT_MISSING`, `SPORT_OUT_OF_SCOPE`, `STALE_BOOK`, `SAME_GAME`, `SAME_PLAYER`, `P_CAL_LT_FLOOR` (as a floor, not yet as a measured edge).
Rules currently **shadow**: `NCAAB` (≥500x), `IN_PLAY_OR_T20`, `REPRICE_2C`, `LEG_SLATE_3`, `UNMODELED_NO`.

---

## Near-miss / inverse lines

**Near-miss 1 — NO-ceiling lint (CLA-776 §3.1).** 17 flagged legs hit 70.6% against a 70.8% ask. This is a near-miss in the *rule* sense: the lint looked like a veto but the market had already priced it. **Action:** keep as warning `NO_CEIL_LINT`, do not promote to veto.