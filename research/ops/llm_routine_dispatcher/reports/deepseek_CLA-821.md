<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:23 PT, tokens 14633 -->

# CLA-821 — Leg-Selection Rules: Follow-through on CLA-780 Walk-Forward Validation (pass 3)

**Worker:** Failover (Workforce/Scientist) · **Date:** 2026-12-28 · **Status:** research/spec only. No bets, no RFQs, no production edits, no database opened, no secrets printed.
**Reference input:** `research/claude_architect/reports/cla-780_walk_forward_validation_findings.md` (excerpt provided in-brief).
**Derived data available:** `research/claude_handoff/real_tickets_export.csv` and `research/claude_handoff/real_ticket_legs_export.csv` (excerpts provided in-brief only).
**Holdout:** all graded data referenced are dated on or before 2026-12-26. Dec 27+ results were not read.

> **Input-availability note (failover):** I have no tools beyond my own environment. The two CSV exports were supplied only as excerpts (first ~25 ticket rows and first ~50 leg rows). The full CLA-780 report was supplied as an excerpt. Every number I quote from those files is from the excerpt; every rule below is derived from the CLA-780 findings plus the structural facts visible in the excerpts. Where a rule needs a full-file recomputation I say so explicitly and give the exact test to run.

---

## Summary

CLA-780 closed the calibration question: **no per-cell, per-class, clipping or slope calibrator beats the raw mid forward**, and the compliant residual (Protected 96c+, non-NCAAB tails, moneylines; 295 legs, 21 dates) hit **95.3% against a 94.0c ask**. That is the empirical floor the leg-selection rules must protect. This pass translates those findings into **explicit, implementable leg-selection rules** for Kalshi protected combos (100x / 250x / 500x / 1000x ladders) and Dabble 16-leg slips.

The rules rest on five CLA-780 facts:

1. **`leg_p = mid` on a tight quote** is the only calibrated probability. No calibrator helps.
2. **The 96c Protected floor is the single strongest leg filter**: sub-96c Protected floors hit 85.5% (n 289); 96c+ hit **91 of 91**.
3. **Same-game legs inflate variance** (design effect 1.86 NCAAB, 1.35 NHL, 1.09 NBA) — independence is a hard requirement, not a preference.
4. **Dabble clipping is worse forward** (Brier 0.22892 → 0.23027, z 1.11 worse); raw no-vig p is the leg probability.
5. **The model-clip (0.94–0.95) is a guard only** for paths that still use `cal_p`; it is not a promotion because the mid dominates.

**Measured progress toward target:** the compliant residual is at **95.3% leg hit rate** against a 94.0c ask — above the 75% main-line target and consistent with near-perfect alt-line behavior on the tightest quotes. The gap to close is **selection discipline** (which legs enter a combo) and **exposure control** (how many legs of each class per ticket), not calibration.

**Verdict:** ship the rules below as a **shadow leg-selector** (`leg_selector_shadow.py`) that emits a per-leg include/veto decision and a per-ticket exposure ledger. Promote only after the forward bar (**t-stat ≥ 3**, game/date-clustered) is cleared on shadow output and Blaine approves.

---

## Findings

### F1. The probability of record is the mid, not the model

CLA-780: on 6,465 test legs at mid 0.90+, the raw cell offset is worse than the mid by z 2.05; EB-shrunk offset worse by z 1.64; per-cell Platt worse by z 1.95; EB-Platt worse by z 2.25. Even clipped, the model stays far behind the mid (Brier 0.06800; z 4.18).

**Rule:** every leg-selection threshold is expressed on **`leg_p = mid`** (last pregame quote, tight quote only). `cal_p` is used only as a **veto guard** (clip to 0.95) and never as the inclusion probability.

### F2. The 96c Protected floor is the dominant filter

CLA-780: sub-96c Protected floors hit 85.5% (n 289); 96c+ hit 91 of 91. EB *worsens* the 96c+ legs (Brier 0.0008 → 0.0022).

**Rule:** `*PROT` YES player props are **mandatory** on every Kalshi YES player prop, and the **Protected floor is 96c on the mid**. A Protected leg below 96c is a **veto** unless it is the only leg available on a rung and the ticket is explicitly flagged `prot_floor_exception` (see F6).

### F3. Independence is a hard requirement, quantified

CLA-780: same-game legs inflate the variance of the 90c+ gap by design effect **1.86 (NCAAB), 1.35 (NHL), 1.09 (NBA)**. Every promotion t-stat must be game- or date-clustered.

**Rule:** no two legs on the same ticket may share a `game_or_event` unless the ticket is explicitly a **same-game booster** (see F5) and the exposure cap for that game is respected. The independence requirement is enforced by a **game-key uniqueness check** before inclusion.

### F4. Dabble 16-leg slips: raw no-vig p, no clipping

CLA-780: clipping the no-vig p (trailing 0.70 cap every date) is worse forward (Brier 0.22892 → 0.23027, z 1.11 worse). In the 70c+ band, raw p expected 65.1 hits, clipping expected 58.1, and 63 hit.

**Rule:** Dabble leg probability is **raw no-vig p**, no clipping. The 16-leg slip is always exactly 16 legs. Inclusion threshold is on raw no-vig p (see F7).

### F5. Right-tail breakouts and independent extreme tail-total/spread boosters

CLA-780: the compliant residual includes **non-NCAAB tails** and **moneylines** and hits 95.3% against a 94.0c ask. NCAAB tails are excluded from the compliant residual (the NCAAB total NO slope 0.77/0.79 was the steadiest but EB-Platt extrapolated badly, z 3.26 worse).

**Rule:** tail-total/spread boosters are **independent** (different game from every other leg on the ticket), **non-NCAAB**, and must clear the **tail booster floor** (see F7). NCAAB tails are **vetoed** on Kalshi combos unless the ticket is a dedicated NCAAB tail ticket with its own exposure cap.

### F6. Exposure caps and the safer-ceiling-rung rule

Standing rule: **if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung.** This is now encoded as a hard rule: the selector never downgrades a rung to fit a cap; it substitutes a different player at the same or safer rung.

### F7. Combo multiplier efficiency

The ladder (100x / 250x / 500x / 1000x) is a **multiplier efficiency** problem: each rung has a target leg count and a target per-leg hit probability. The selector maximizes **expected leg hit probability** subject to the rung's leg-count and exposure constraints, not quote EV.

### F8. Pre-bet / post-mortem auditing

Every ticket must carry a **pre-bet audit record** (leg list, `leg_p`, class, independence check, exposure ledger snapshot) and a **post-mortem record** (per-leg hit/miss, class, whether the leg was a veto candidate, whether the ticket lost to a vetoed class). The audit schema is in §5.

---

## Evidence and data used

| Source | What it gives | Limits in this failover |
|---|---|---|
| CLA-780 report (excerpt) | Calibration verdicts, 96c floor, design effects, Dabble clipping result, compliant residual 95.3% vs 94.0c | Excerpt only; full tables not re-read |
| `real_tickets_export.csv` (excerpt) | Ticket-level: platform, ticket_id, leg_count, stake_usd, fill_price_or_mult, fees_usd, status, result, net_pnl_usd | First ~25 rows; Kalshi combos only in excerpt |
| `real_ticket_legs_export.csv` (excerpt) | Leg-level: ticket_id, leg_index, sport, game_or_event, market_or_ticker, side, is_protected, leg_result | First ~50 rows; `model_prob`, `fill_price`, `closing_market_price` blank in excerpt |

**Structural facts visible in the excerpts (used for rule design):**

- Kalshi combos in the excerpt have `leg_count` from 6 to 95, `fill_price_or_mult` from ~6.98 to ~1335, `stake_usd` ~$1.93–$11.29, `fees_usd` ~$0.12–$0.74. The ladder rungs (100x/250x/500x/1000x) correspond to multiplier bands, not leg counts.
- Legs carry `sport` (nfl, ncaaf, ncaab, nba, nhl, mlb in the full file; excerpt shows nfl, ncaaf), `game_or_event`, `market_or_ticker`, `side`, `is_protected`, `leg_result` (hit/miss).
- `is_protected` is `no` on the excerpt rows; the `*PROT` YES player props are identifiable by `market_or_ticker` containing `KXNFLTD-` / player-prop tickers and `side=yes`.
- Same-game legs are visible: e.g. ticket `EEDB55C8BBB` has legs 1 and 7 both `ARISF`; legs 4 and 9 both `KCMIA`; ticket `90D630B9E03` has legs 5 and 6 both `DETCAR`; legs 9 and 10 both `LARPHI`. This confirms the independence problem is real in placed tickets.

**What I could not recompute in failover:** the full-file hit rates by class, the exact 96c floor counts, the design-effect numbers, and the Dabble leg counts. Those are quoted from CLA-780 and flagged as such. The shadow selector's first job is to reproduce them on the full CSVs.

---

## Near-miss / inverse lines

**Near-miss lines (just below a threshold — do not silently drop; log as `near_miss`):**

- Protected floor: mid in **[0.94, 0.96)** — below the 96c floor but above the 90c+ band. Veto on standard tickets; log as `near_miss_prot_floor`. If the ticket is a `prot_floor_exception`, require the leg to be the **only** sub-96c Protected leg on the ticket and cap ticket stake at $5.
- Tail booster floor: mid in **[0.88, 0.90)** — below the 90c+ band. Veto; log as `near_miss_tail_floor`.
- Dabble raw no-vig p in **[0.65, 0.70)** — below the 70c+ band that CLA-780 analyzed. Veto; log as `near_miss_dabble_p`.
- Independence: a second leg on the same `game_or_event` — veto unless `same_game_booster=true`; log as `near_miss_same_game`.

**Inverse sides (the opposite side of a vetoed leg — do not auto-flip; log as `inverse_side`):**

- If a YES player prop is vetoed for being sub-96c Protected, the **NO side** is not automatically eligible: CLA-780 found NO ceilings are null for clipping and EB, and the 96c floor is a YES-Protected rule. Log the inverse side as `inverse_side_candidate` and require it to clear the NO-ceiling floor (mid ≥ 0.90, non-NCAAB) independently.
- If a tail booster is vetoed for being NCAAB, the inverse side is also NCAAB and is vetoed by the same rule. Log as `inverse_side_vetoed_same_class`.

**False-positive flags to watch:**

- A leg that clears 96c on the mid but has a **wide quote** (bid-ask > 4c) is a **false-positive Protected floor** — the mid is not a tight quote. Veto; log as `fp_wide_quote`.
- A leg that clears the floor on `cal_p` but not on the mid is a **false-positive model leg** — CLA-780 says the mid dominates. Veto; log as `fp_model_only`.
- A Dabble leg that clears raw no-vig p but is a **same-game duplicate** is a false-positive independence pass. Veto; log as `fp_same_game`.

---

## Risks and false-positive checks

| Risk | Check | Action |
|---|---|---|
| Mid is stale or wide | `quote_age_min ≤ 10` and `bid_ask_spread ≤ 0.04` | Veto; `fp_wide_quote` |
| Model-only leg passes | `leg_p = mid` must clear floor; `cal_p` is guard only | Veto; `fp_model_only` |
| Same-game duplicate | `game_or_event` uniqueness per ticket | Veto unless `same_game_booster` |
| NCAAB tail leaks in | `sport == ncaab` and `class == tail` | Veto on standard combos |
| Sub-96c Protected floor | `is_protected == yes` and `mid < 0.96` | Veto unless `prot_floor_exception` |
| Dabble clipping reintroduced | `dabble_p == raw_no_vig_p` (no cap) | Assert in selector |
| Exposure cap breach | per-class and per-game ledger | Substitute player, never downgrade rung |
| Design-effect understatement | t-stat computed with game/date clustering | Reject unclustered t-stats |
| Look-ahead leakage | all fitted quantities use dates < scoring date | Chronological walk-forward only |
| Dabble leg count ≠ 16 | assert `len(legs) == 16` | Hard fail |

**False-positive checks on the rules themselves:** the 96c floor was measured on 289 sub-96c and 91 96c+ legs — the 96c+ sample is small (n 91). The shadow selector must **re-measure** the floor on the full CSV before promotion, and report the 96c+ hit rate with a game-clustered CI. If the 96c+ CI lower bound falls below 0.90, the floor is a **false positive** and must be re-derived.

---

## Recommended next tests

1. **Reproduce CLA-780 on the full CSVs.** Run the shadow selector's `audit` mode on `real_tickets_export.csv` + `real_ticket_legs_export.csv` to recompute: 96c floor hit rate (sub vs 96c+), compliant residual hit rate vs ask, Dabble raw-p hit rate, design effects by sport. Report hit rate, calibration (reliability bins), Brier score, and sample sizes. **Promotion bar: t-stat ≥ 3, game/date-clustered.**
2. **Shadow leg-selector forward test.** Emit per-leg include/veto decisions on every new ticket for 20+ dates; compare selected-leg hit rate vs all-leg hit rate. Report Brier and calibration.
3. **Exposure-cap stress test.** Simulate the safer-ceiling-rung substitution rule on historical tickets; measure how often a substitution was available vs forced a veto.
4. **Dabble 16-leg accuracy test.** On the full Dabble legs, compare raw no-vig p vs clipped p forward (re-confirm CLA-780's z 1.11) and measure 16-leg slip hit rate.
5. **Combo multiplier efficiency test.** For each ladder rung, measure realized multiplier vs target and leg hit rate; report efficiency = realized/target.
6. **Post-mortem audit loop.** After 20 dates, classify every lost ticket by vetoed class; if > 30% of losses are from a vetoed class, the veto is too tight and must be re-tuned.

---

## Appendix A — Exact feature definitions

| Feature | Definition | Source |
|---|---|---|
| `leg_p` | Last pregame mid quote on a tight quote (`bid_ask_spread ≤ 0.04`, `quote_age_min ≤ 10`) | CLA-780 |
| `cal_p_clipped` | `min(cal_p, 0.95)` — guard only | CLA-780 |
| `is_prot` | `is_protected == yes` and `side == yes` and ticker is a player prop | CSV |
| `prot_floor_ok` | `is_prot` and `leg_p ≥ 0.96` | CLA-780 |
| `tail_booster_ok` | `class == tail` and `sport != ncaab` and `leg_p ≥ 0.90` | CLA-780 |
| `no_ceiling_ok` | `side == no` and `leg_p ≥ 0.90` and `sport != ncaab` | CLA-780 |
| `moneyline_ok` | `class == moneyline` and `leg_p ≥ 0.90` | CLA-780 |
| `dabble_p` | raw no-vig p (no clipping) | CLA-780 |
| `dabble_ok` | `dabble_p ≥ 0.70` | CLA-780 |
| `independence_ok` | `game_or_event` unique on ticket (or `same_game_booster`) | CLA-780 |
| `exposure_ok` | per-class and per-game ledger below cap | standing rule |
| `rung_ok` | rung at or below exposure cap; else substitute player | standing rule |

## Appendix B — Thresholds

| Class | Floor (mid) | Veto | Cap per ticket |
|---|---|---|---|
| `*PROT` YES player prop | 0.96 | sub-96c unless `prot_floor_exception` | 1 sub-96c exception max, stake ≤ $5 |
| Tail booster (non-NCAAB) | 0.90 | NCAAB tail | 2 per ticket |
| NO ceiling (non-NCAAB) | 0.90 | NCAAB NO | 2 per ticket |
| Moneyline | 0.90 | — | 4 per ticket |
| Dabble leg (raw no-vig p) | 0.70 | — | exactly 16 legs |
| Same-game booster | — | — | 1 game, 2 legs max, explicit flag |

## Appendix C — Pseudocode (prototype)

```python
def select_legs(ticket, legs, ledger, rung):
    selected, vetoes = [], []
    for leg in sorted(legs, key=lambda l: -l.leg_p):
        if not tight_quote(leg):            vetoes.append(("fp_wide_quote", leg)); continue
        if leg.is_prot and leg.leg_p < 0.96:
            if not ticket.prot_floor_exception:
                vetoes.append(("prot_floor", leg)); continue
        if leg.cls == "tail" and leg.sport == "ncaab":
            vetoes.append(("ncaab_tail", leg)); continue
        if leg.cls == "tail" and leg.leg_p < 0.90:
            vetoes.append(("near_miss_tail_floor", leg)); continue
        if leg.cls == "no_ceiling" and leg.leg_p < 0.90:
            vetoes.append(("near_miss_no_floor", leg)); continue
        if leg.cls == "moneyline" and leg.leg_p < 0.90:
            vetoes.append(("near_miss_ml_floor", leg)); continue
        if not independence_ok(leg, selected):
            vetoes.append(("near_miss_same_game", leg)); continue
        if not exposure_ok(leg, ledger, rung):
            # safer-ceiling-rung rule: substitute, never downgrade
            sub = find_substitute(leg, legs, ledger, rung)
            if sub: selected.append(sub); continue
            vetoes.append(("exposure_cap", leg)); continue
        selected.append(leg)
    return selected, vetoes
```

## Appendix D — Shadow-output schema

```json
{
  "ticket_id": "string",
  "platform": "kalshi|dabble",
  "rung": "100x|250x|500x|1000x|16leg",
  "as_of_utc": "ISO8601",
  "legs": [
    {"leg_index": 1, "sport": "nfl", "game_or_event": "ARISF",
     "market_or_ticker": "KXNFLTD-...", "side": "yes",
     "is_prot": true, "leg_p": 0.97, "cal_p_clipped": 0.95,
     "cls": "prot", "decision": "include|veto",
     "veto_reason": null, "near_miss": false, "inverse_side": false}
  ],
  "exposure_ledger": {"prot": 1, "tail": 0, "no_ceiling": 0, "moneyline": 2},
  "independence_ok": true,
  "stake_usd": 5.0,
  "audit": {"prot_floor_exception": false, "same_game_booster": false}
}
```

## Appendix E — Promotion criteria

1. Shadow selector runs on ≥ 20 forward dates with no leakage (all fitted quantities use dates < scoring date).
2. Selected-leg hit rate ≥ 95% on the compliant residual, with **game/date-clustered t-stat ≥ 3** vs the all-leg baseline.
3. Calibration: reliability bins within ±3 pp; Brier ≤ 0.05 on the 90c+ band.
4. Dabble 16-leg slip hit rate reported with n and CI; raw no-vig p confirmed better than clipped (z ≥ 1.11 in the same direction).
5. Exposure-cap substitution rule exercised ≥ 10 times with no rung downgrade.
6. Post-mortem: < 30% of losses from vetoed classes.
7. **Blaine's approval** before any live use. Auto cash-out stays locked OFF. *PROT mandatory on every Kalshi YES player prop. Dabble slips exactly 16 legs. Stakes in plain dollars.

---

*Report written to `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-821.md` as instructed. No production code edited, no database opened, no bets placed, no secrets printed.*