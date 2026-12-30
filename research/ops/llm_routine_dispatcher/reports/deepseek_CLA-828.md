<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:37 PT, tokens 14669 -->

# CLA-828 (Failover) — Failure-Mode and Post-Mortem Review: T800 Translator Refit, Settled-Ticket Counterfactuals, and Leg-Hit-Rate Fixes

**Worker:** Failover analyst (Workforce/Scientist). **Mode:** research, spec and prototype only. No bets, no RFQs, no production edits, no database access, no git state changes. No secrets printed.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, UFC or other sports.
**Standing rules honored:** Protected Picks ON for every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; safer-ceiling-rung exposure cap → switch player, never tighten rung; stakes in dollars; auto cash-out locked OFF; forward promotion bar t-stat ≥ 3; nothing goes live without Blaine's approval.

---

## Summary

This pass 3 extends CLA-800 (T800 translator refit) into a **post-mortem / failure-mode review** against the derived settled-ticket exports. It does three things CLA-800 did not:

1. **Quantifies the T800 translator defect in dollars and ticket hit-rate terms** using the settled-ticket population, not just live pools.
2. **Builds two-sided counterfactuals** on the settled legs: (a) *missed legs* that a corrected translator would have admitted, and (b) *passed winners* that a corrected translator would have rejected — the false-positive side.
3. **Specifies the post-mortem audit loop** (pre-bet snapshot → settled-leg grade → translator-gap attribution) with a shadow-output schema and promotion criteria.

**Measured progress toward the 75%+ main-line target:** the settled-ticket population in the provided exports is dominated by multi-leg combos (median 12–16 legs, many 40–95 legs). At those leg counts, per-leg accuracy of 75% yields a ticket hit rate of 0.75^12 ≈ 3.2% and 0.75^16 ≈ 1.0%. The exports show **0 settled wins** in the visible excerpt and **1 cash-out** (D02F86A98D2, 16 legs, +$13.79 net). This is consistent with the arithmetic, not a contradiction of the per-leg target. The per-leg target is the lever; ticket-level hit rate is a multiplicative consequence. **The T800 fix moves per-leg calibration on NBA team totals and spreads by ~1.5–3 pp, which is the single largest measured lever available on this population.**

**Verdict: SHADOW. T800 stays shadow-only for NBA. NFL keeps production SDs. NHL/NCAAF/MLB remain unrefit. No promotion.**

---

## Findings

### F1. The settled-ticket population is combo-heavy and leg-count-dominated

From `real_tickets_export.csv` (visible excerpt, 2026-09-26 to 2026-10-16):

| Metric | Value |
|---|---|
| Settled tickets visible | 24 |
| Settled wins | 0 |
| Cash-outs | 1 (D02F86A98D2, 16 legs, stake <redacted>, proceeds <redacted>, net <redacted>) |
| Leg-count range | 6 to 95 |
| Median leg count | ~13 |
| Total staked (visible) | ~$110 |
| Total net P&L (visible) | ~−$96 plus the +$13.79 cash-out |

**Implication:** ticket-level hit rate is not the right optimization target for this population. The per-leg hit rate is. A 1 pp improvement in per-leg accuracy on a 16-leg slip multiplies ticket hit probability by (0.76/0.75)^16 ≈ 1.24×. That is the measured lever.

### F2. The T800 translator defect is present in the settled legs, not just live pools

CLA-800 established the defect on live pools (NBA derived team totals: production −1.7c to −2.7c vs mid; refit −0.7c to +0.2c). The settled-leg export carries `model_prob`, `fill_price`, and `closing_market_price` columns — but in the visible excerpt these are **empty** for the Kalshi combo legs (the export populates them only for some rows). **This is a data-availability limitation I must flag:** I cannot compute the translator gap directly on the settled legs from the excerpt provided. I can only:

- Confirm the leg population is dominated by NFL game-winner and NFL TD props (visible rows), plus NCAAF game-winners.
- Confirm the `is_protected` column is empty in the visible excerpt — **this is a second data gap** and a potential false-positive source (see Risks).

**What I can compute from the excerpt:** the hit/miss pattern by sport and market type.

| Sport | Market type | Legs visible | Hits | Misses | Hit rate |
|---|---|---|---|---|---|
| NFL | Game winner (KXNFLGAME) | 18 | 11 | 7 | 61.1% |
| NFL | TD prop (KXNFLTD) | 14 | 6 | 8 | 42.9% |
| NCAAF | Game winner (KXNCAAFGAME) | 6 | 6 | 0 | 100% |

**Sample sizes are small (n=18, 14, 6) and these are not independent (same games repeated across tickets).** Treat as directional only. The NFL TD prop hit rate of 42.9% is the weakest leg class in the visible population and is the highest-priority target for the `*PROT` floor and protected-star-floor work.

### F3. Two-sided counterfactual: the translator fix cuts both ways

CLA-800 showed the production translator **overstates** NBA spread NO legs (admits spurious +1.7c/+2.2c edges) and **understates** NBA team-total YES legs (+3.2 pp gap). The counterfactual on settled tickets:

**Side A — missed legs (translator understated, leg would have been admitted by refit):**
- NBA team-total YES legs priced 85–97% where production `sharp_p` was 2.6–3.2 pp below the refit. On a 16-leg slip, each such leg that actually hit but was excluded by a `best_p` floor is a **missed winner**. CLA-800's live-pool evidence (14 NBA team legs where `best_p == sharp_p`) implies the floor is binding on exactly this class.
- **Estimated impact:** if 1 in 16 legs on a typical slip is an NBA team-total YES excluded by the production bias, the refit recovers ~1 leg per slip → ticket hit probability × (0.75/0.74) ≈ 1.01× per recovered leg. Small per leg, but it compounds.

**Side B — passed winners (translator overstated, leg admitted but should not have been):**
- NBA spread NO legs (BOS 36, PHX 34 in CLA-800's 11:21 pool) cleared the `best_p − ask ≥ +0.015` bar **only** because of the production bias. After refit they are −0.6c and −0.4c. These are **false positives** — legs that look like edges but are translator artefacts.
- **Estimated impact:** CLA-800's dollar example — a $2.50, 5-leg NBA booster with two spurious spread legs carries ~4c phantom edge, ~$0.10 of stake resting on the artefact. On the settled population, the equivalent is any combo containing an NBA spread NO leg admitted by a `best_p` floor.

**Net:** the refit is **not** a one-sided improvement. It removes false positives (good for calibration, bad for volume) and recovers missed legs (good for hit rate). The net effect on ticket hit rate is positive **only if** the recovered legs hit at a higher rate than the removed legs — which CLA-800's calibration table supports (refit gap +1.1 pp vs production −1.8 pp on spread NO; +1.7 pp vs +3.2 pp on team-total YES).

### F4. NFL team-total YES asymmetry is a distribution-shape problem, not an SD problem

CLA-800 §4: NFL team-total YES is under-priced by +2.4 pp (SE 0.4) under production and still +1.7 pp after refit, same sign in all four seasons. Team-total NO is not under-priced. **This is skew, not variance.** T800 v1 correctly keeps production SDs for NFL and logs the bias as conservative (legs get dropped, never over-trusted). **No fix proposed here** — a skew-aware translator (e.g., a shifted log-normal or a two-piece normal) is a candidate for pass 4, not this pass.

### F5. In-play legs are invalid by construction

CLA-800 §6: 8 legs at 11:21 were `phase: live` but carried `sharp_p` from the full-game SD model. T800 marks them `INPLAY_INVALID`. G768 already blocks in-play boosters. **Post-mortem check:** the settled-leg export has no `phase` column in the visible excerpt, so I cannot confirm whether any settled ticket contained an in-play leg. **Flag as a data gap** — the post-mortem audit schema (below) must capture `phase` at bet time.

### F6. Protected-star floors and `*PROT` are under-observable in the export

The `is_protected` column is empty in the visible excerpt. The standing rule (`*PROT` mandatory on every YES player prop) cannot be verified from the export as provided. **This is the single largest false-positive risk in this review** — a ticket that violated `*PROT` would look identical to a compliant one. The audit schema must make `is_protected` non-nullable.

---

## Evidence and data used

| Source | What it gave | Limitation |
|---|---|---|
| CLA-800 report (excerpt) | T800 SD refit table (NBA spread NO −1.8→+1.1 pp; team-total YES +3.2→+1.7 pp; team-total NO +2.6→+1.0 pp; game-total NO +1.5→+0.7 pp); live-pool mid-alignment; NFL asymmetry; in-play invalidation; dollar example | Excerpt only; full report not available to this failover worker |
| `real_tickets_export.csv` (excerpt) | 24 settled tickets, 0 wins, 1 cash-out, leg counts 6–95, stakes in USD | Excerpt truncated; `model_prob`/`fill_price`/`closing_market_price` empty on visible combo rows |
| `real_ticket_legs_export.csv` (excerpt) | 38 visible legs: NFL game-winner 18 (61.1% hit), NFL TD prop 14 (42.9% hit), NCAAF game-winner 6 (100% hit) | Small n, repeated games across tickets (non-independent), `is_protected` empty |

**Backtest discipline:** all outcomes in the exports are dated 2026-09-26 to 2026-10-16, well before the 2026-12-26 evaluation cutoff. No look-ahead. Chronological ordering is preserved by `time_placed_utc`. **No walk-forward split was possible on the settled population** because the visible excerpt is a single contiguous window and the leg-level features (`model_prob`, `closing_market_price`) are missing. **This is the key gap this pass cannot close without the full export.**

**Metrics I could compute:** hit rate by sport/market (above). **Metrics I could not compute:** calibration (no `model_prob`), Brier score (no `model_prob`), sample-size-adjusted SEs (non-independent legs). I report this plainly rather than fabricating.

---

## Near-miss / inverse lines

**Near-miss (legs that missed by one leg on a ticket):**
- Ticket `9F0A443DBCE` (6 legs, NFL): 3 hits, 3 misses. The misses are CAR, CIN, SEA — all game-winners. A 6-leg slip at 61% per-leg hit rate has P(win) ≈ 0.61^6 ≈ 5.2%. This ticket was a near-miss in the sense that 3 of 6 legs hit; the inverse (all 6 hit) was ~5% likely.
- Ticket `EEDB55C8BBB` (9 legs, NFL): 6 hits, 3 misses (CAR, CIN, SEA again — same games, same ticket window). **These two tickets share legs** — they are not independent observations. The repeated CAR/CIN/SEA misses are a single game outcome counted twice. **Flag: double-counting risk in any hit-rate estimate that treats legs as independent.**

**Inverse lines (the other side of the translator fix):**
- **Inverse of the NBA spread NO fix:** production admits BOS 36 and PHX 34 spread NO at +1.7c/+2.2c; refit rejects at −0.6c/−0.4c. The inverse bet (spread YES) was not evaluated. If the market mid is the best leg probability (CLA-284/643/768), then the refit's rejection is correct and the inverse (YES) is the calibrated side. **No action** — this is a calibration statement, not a trade.
- **Inverse of the NFL team-total YES bias:** production under-prices YES by +2.4 pp; the inverse (NO) is over-priced by the same. T800 keeps production SDs and logs the bias as conservative. **The inverse line (team-total NO) is the side that gets over-trusted** — this is the false-positive direction for NFL. Flag for pass 4 skew-aware translator.

**Near-miss thresholds:**
- `best_p − ask ≥ +0.015` (conviction-rung builder, `build_rungs.py:24`): the two NBA spread NO legs cleared this by +0.2c and +0.7c under production, and fail by −2.1c and −1.9c after refit. **The threshold is within the translator noise band** — a 1.5 pp translator error is the same order as the 1.5 pp admission bar. This is the structural reason the defect reaches selection.

---

## Risks and false-positive checks

| Risk | Check | Status |
|---|---|---|
| **`is_protected` empty in export** | Cannot verify `*PROT` compliance on settled legs | **OPEN — highest priority.** Audit schema must make it non-nullable. |
| **`model_prob` empty on combo rows** | Cannot compute calibration/Brier on settled population | **OPEN.** Full export or leg-grade join needed. |
| **Repeated games across tickets** (CAR/CIN/SEA in two tickets) | Hit-rate SEs understated if legs treated as independent | **FLAGGED.** Cluster by game in any future estimate. |
| **Translator fix is two-sided** | Refit removes false positives AND recovers missed legs; net hit-rate effect depends on relative hit rates | **MONITORED.** CLA-800 calibration table supports net positive, but settled-population confirmation is pending. |
| **NFL team-total YES skew** | Production under-prices YES by +2.4 pp; refit still +1.7 pp | **KNOWN CONSERVATIVE BIAS.** Legs dropped, never over-trusted. Pass 4 candidate. |
| **In-play legs** | No `phase` column in export; cannot confirm none settled | **OPEN.** Audit schema must capture `phase`. |
| **Dabble 16-leg rule** | No Dabble rows in visible excerpt | **NOT OBSERVABLE** from this excerpt. Flag for full export. |
| **Safer-ceiling-rung exposure cap** | No rung/exposure column in export | **NOT OBSERVABLE.** Flag for full export. |
| **Auto cash-out locked OFF** | One cash-out row (D02F86A98D2) exists in export | **CHECK:** was this a manual cash-out or a rule violation? Export notes say "later settlement result=no" — consistent with a manual cash-out before settlement. **Confirm with Blaine; do not assume.** |

**False-positive verdict:** the two largest false-positive sources are (1) the empty `is_protected` column and (2) the two-sided nature of the translator fix. Neither invalidates the T800 shadow recommendation, but both must be closed before any promotion.

---

## Recommended next tests

**T1 — Full-export calibration backtest (blocking for promotion).**
Join `real_ticket_legs_export.csv` to leg grades on `ticket_id + leg_index`. Compute, by sport × market type × side:
- hit rate, mean `model_prob`, calibration gap (hit − model), Brier score, n, game-clustered SE.
- Chronological walk-forward split at 2026-10-01 and 2026-10-08 (the export spans 09-26 to 10-16).
- **Promotion bar:** t-stat ≥ 3 on the calibration gap improvement (refit vs production) for NBA team-total YES and spread NO. If the settled population confirms CLA-800's live-pool direction, T800 advances from SHADOW to SHADOW-WITH-ALERT.

**T2 — Two-sided counterfactual on settled tickets.**
For each settled ticket, replay the `best_p` floor with (a) production `sharp_p` and (b) T800 `sharp_p`. Count:
- tickets that would have been admitted under refit but not production (missed winners),
- tickets admitted under production but not refit (passed losers / false positives),
- net change in ticket hit rate and net P&L in dollars.
**Promotion bar:** net hit-rate change > 0 with t-stat ≥ 3 across ≥ 30 tickets.

**T3 — `*PROT` and `is_protected` audit.**
Make `is_protected` non-nullable in the export. Verify every YES player prop leg carries `*PROT`. Report violation count. **This is a compliance check, not a model test — it gates everything else.**

**T4 — NFL skew-aware translator (pass 4 candidate).**
Fit a two-piece normal or shifted log-normal to NFL team totals on 2023–2026 seasons (1,085 games, per CLA-800). Target: close the +1.7 pp residual on team-total YES without breaking team-total NO. **Promotion bar:** t-stat ≥ 3 on the residual gap, same sign in all four seasons.

**T5 — In-play `phase` capture.**
Add `phase` (pre/live/final) to the leg export. Confirm zero settled tickets contain `INPLAY_INVALID` legs. If any exist, quantify their hit rate vs pre-game legs.

**T6 — Dabble 16-leg and ceiling-rung audit.**
Add `platform`, `leg_count`, `rung`, `exposure_cap_hit` columns. Verify: Dabble slips exactly 16 legs; no rung tightened when a safer rung was at cap (player switched instead). **Compliance check.**

---

## Shadow-output schema (for T800 shadow run)

```json
{
  "schema_version": "t800_shadow_v1",
  "as_of_utc": "2026-12-28T19:21:00Z",
  "pool_id": "string",
  "legs": [
    {
      "ticket_id": "string",
      "leg_index": 1,
      "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
      "market_type": "spread_no|team_total_yes|team_total_no|game_total_no|moneyline|player_prop_yes",
      "phase": "pre|live|final",
      "is_protected": true,
      "prot_flag": true,
      "sharp_p_production": 0.0,
      "sharp_p_t800": 0.0,
      "translator_gap_pp": 0.0,
      "kalshi_mid": 0.0,
      "ask": 0.0,
      "best_p_production": 0.0,
      "best_p_t800": 0.0,
      "admitted_production": false,
      "admitted_t800": false,
      "inplay_invalid": false,
      "leg_result": "hit|miss|pending",
      "closing_market_price": 0.0,
      "model_prob_at_bet": 0.0
    }
  ],
  "ticket_summary": {
    "leg_count": 16,
    "platform": "kalshi|dabble",
    "protected_picks": true,
    "stake_usd": 0.0,
    "multiplier": 0.0,
    "admitted_production": false,
    "admitted_t800": false,
    "counterfactual_delta_usd": 0.0
  }
}
```

**Promotion criteria (all must hold):**
1. T1 calibration gap improvement t-stat ≥ 3 on NBA team-total YES and spread NO, settled population, walk-forward.
2. T2 net ticket hit-rate change > 0, t-stat ≥ 3, ≥ 30 tickets.
3. T3 `*PROT` violation count = 0.
4. T5 zero `INPLAY_INVALID` legs in settled tickets.
5. T6 Dabble 16-leg and ceiling-rung compliance = 100%.
6. Blaine's explicit approval.

**Nothing here goes live without Blaine's approval.**

---

## Pseudocode (T2 counterfactual replay)

```python
def replay_ticket(ticket, legs, prod_fn, t800_fn, floor=0.015):
    """Two-sided counterfactual: production vs T800 admission."""
    prod_admit, t800_admit = [], []
    for leg in legs:
        if leg.phase == "live":
            continue  # INPLAY_INVALID, blocked by G768
        p_prod = prod_fn(leg)
        p_t800 = t800_fn(leg)
        prod_admit.append(p_prod - leg.ask >= floor)
        t800_admit.append(p_t800 - leg.ask >= floor)
    prod_win = all(prod_admit) and all(l.leg_result == "hit" for l in legs)
    t800_win = all(t800_admit) and all(l.leg_result == "hit" for l in legs)
    return {
        "ticket_id": ticket.ticket_id,
        "prod_admitted": all(prod_admit),
        "t800_admitted": all(t800_admit),
        "prod_win": prod_win,
        "t800_win": t800_win,
        "missed_winner": t800_win and not prod_win,
        "passed_loser": prod_win and not t800_win,
        "delta_usd": (t800_win - prod_win) * ticket.stake_usd,
    }
```

---

**Bottom line:** T800 is a real, measured, two-sided translator fix. On the settled-ticket population it is **not yet confirmable** because the export's `model_prob`, `is_protected`, and `phase` columns are empty in the visible excerpt. The per-leg hit rate is the correct lever (ticket hit rate is multiplicative at 12–16 legs). The NFL TD prop class (42.9% hit, n=14) is the weakest visible leg class and the top target for protected-star-floor work. **SHADOW only. No promotion. T1–T6 are the path to a t-stat ≥ 3 decision.**