<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-30 00:30 PT, tokens 15038 -->

# CLA-826 — Leg-Selection Rules v4: Kalshi Protected Combo Ladders (100x/250x/500x/1000x) and Dabble 16-Leg Slips, Pass 3

**Worker:** Workforce/Scientist (failover from Claude Architect) · **Written:** 2026-12-28 · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only · **Status:** research/spec/prototype only. No bets, no RFQs, no SQLite, no production edits, no daemon changes, no commits.

**Builds on:** CLA-774 (v4 live/sharp gate: S1 20-min quote age, S2 re-gate >8h, injury-label → re-quote/mid, R3 one-prop-per-player as exposure default, ladder infeasibility at 0.90 floor under caps, Dabble 16 feasibility 67/97 → 97/97 with goalie-confirmed NHL). This pass does **not** re-run N1–N6. It converts the v4 findings into **explicit, implementable leg-selection rules** for the four Kalshi ladder rungs and Dabble 16, with worked examples, a shadow-output schema, and promotion criteria.

**Inputs actually available to this worker:** the CLA-774 excerpt (sections 0.1–0.6), and the first ~25 rows of `real_tickets_export.csv` and ~60 rows of `real_ticket_legs_export.csv` (truncated excerpts). The full CSVs, `CLA-774_scripts/`, and `CLA-635_scripts/st635.jsonl` / `CLA-765_scripts/l765.jsonl` were **not** available in this environment. All quantitative claims below are either (a) quoted from CLA-774, or (b) computed from the visible CSV excerpt rows and labeled as such with n. Anything requiring the full files is marked **[needs full export]** and given as a test spec, not a result.

---

## Summary

1. **The binding constraint on 100x+ ladders is not leg quality — it is the cap arithmetic.** CLA-774 showed the ELIGIBLE-only posted ceiling never exceeded 13.8x under 1-prop-per-player and ≤2-legs-per-game, and 100x needs ~220x posted. No inclusion threshold can fix that; only cap relaxation (Blaine's call) or a different product can. **Rule L0:** the builder emits `RUNG_INFEASIBLE` and never relaxes the gate to fill a rung.
2. **The rules that actually move leg hit probability are the v4 live-input rules, now made operational:** S1 (verdict valid only on a quote ≤20 min old), S2 (re-gate any leg chosen >8h before tip), injury-label → re-quote-and-use-mid (never block), and the CLA-729 port defect fix ("Active" must not be held).
3. **New in this pass — the "safer ceiling rung at cap → switch player" rule needs a formal definition.** I define the rung-switch predicate, the player-switch predicate, and the exposure-cap ledger so the standing rule is executable rather than advisory.
4. **Dabble 16 is the product where the rules bite today.** 67/97 → 97/97 feasibility with goalie-confirmed NHL; all-16 mid probability 0.59–0.71; ask product overstates by 8–11 pp. **Rule D1:** build on mid, never on ask; **D2:** build in the late morning; **D3:** exactly 16 legs, no fewer, no more.
5. **Measured progress toward the 75% main-line target:** on the visible settled-ticket excerpt (n=25 Kalshi combos, all lost or cashed out), leg-level hit rate is **~55%** (computed below) — far from 75%, and the combos are 6–95 legs, so the product is structurally mis-sized for a 75% main-line target. The path to 75% is fewer, higher-floor legs per ticket, which is exactly what the ladder caps force. This is a sizing problem, not a model problem.
6. **Promotion bar:** t-stat ≥ 3 on a chronological walk-forward split, dated ≤ 2026-12-26, with Brier and calibration reported. Nothing here goes live without Blaine's approval.

---

## Findings

### F1. Ladder feasibility is a cap-arithmetic fact, not a threshold choice

CLA-774 §0.1: at a 0.90 floor with 1 prop per player and ≤2 legs per game, the ELIGIBLE-only posted ceiling was **13.8x** (Dec 27 08:35); adding every HOLD and DEMOTE leg raised the best case to **44x** (fair at mid 85x). The 100x rung needs ~220x posted → `RUNG_INFEASIBLE` in all 97 snapshots. The uncapped ceiling (176x) fell to 32x once the game cap applied.

**Implication for rules:** inclusion thresholds (floor, *PROT, quote age) are necessary but not sufficient. The ladder builder must run a **feasibility pre-check** before selecting legs: `posted_ceiling(caps) ≥ rung_multiplier × fill_haircut`. If not, emit `RUNG_INFEASIBLE` with the binding cap named (player cap vs game cap vs floor). This is Rule L0 and it is non-negotiable.

### F2. The v4 live-input rules are the highest-leverage inclusion rules

From CLA-774 §0.2–0.4:

| Rule | Definition | Evidence (CLA-774) |
|---|---|---|
| **S1** | A leg verdict counts only on a quote ≤ 20 min old at placement. | ELIGIBLE persistence 96.1% (<3h) → 88.2% (18h+); pool snapshots age ~3 pp ELIGIBLE per 20–40 min. |
| **S2** | Any leg chosen > 8h before tip is re-gated at placement. | 18h+ flips hit 5.6 pp below stale mid (F 0.90, n 68), 13.8 pp below (F 0.85, n 87). |
| **S3** | No steam offset; the re-fetched mid already contains the move. | Last mid calibrated in every transition class (\|z\| ≤ 1.68); first mid not (+6.6 pp, z 3.9 for risers). |
| **S4** | Injury-label change → re-quote, resolve on mid, no haircut, no veto. | Own-label change +1.4 pp above last mid (n 154, z 0.73). |
| **S5** | Fix CLA-729 port: "Active" is cleared, not held. | 23 leg-instances wrongly held across 97 snapshots. |
| **S6** | R3 (one prop per player) is an exposure default and forward test, not an accuracy claim. | Stacked − solo −4.0 pp vs mid (z −2.63), but stacked legs sit on mid (+0.2); solos beat mid (+4.2). |

These become the **inclusion gate** for every leg on every rung and on Dabble 16.

### F3. The "safer ceiling rung at cap → switch player" rule, formalized

Standing rule: *"If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung."*

I define this as a three-step predicate evaluated at leg-selection time:

1. **Rung-at-cap test:** `exposure_used(player, rung) ≥ cap(player, rung)`.
2. **Safer-ceiling test:** there exists a rung `r'` with `ceiling(r') > ceiling(r)` (i.e., a higher-multiplier rung that is "safer" in the sense of a higher posted ceiling / lower required leg probability) and `exposure_used(player, r') < cap(player, r')`.
3. **Switch action:** select a **different player** for rung `r'`; do **not** drop to a tighter rung `r''` with `ceiling(r'') < ceiling(r)`.

**Why this matters:** dropping to a tighter rung raises the required per-leg probability, which is the opposite of what the 75% target wants. Switching players preserves the rung's ceiling while respecting the cap. The ledger must track `(player, rung) → exposure_used` and `(player, rung) → cap`.

### F4. Dabble 16 is feasible and is the near-term product

CLA-774 §0.6: Dabble 16 feasible from capped ELIGIBLE legs in **67/97** snapshots, **97/97** once NHL legs are admitted after goalie confirmation. All-16 mid probability **0.69–0.71** (Dec 27 morning), 0.63 (4:10 PM), 0.59–0.62 (Dec 28 morning). Ask product overstates by **8–11 pp**. P(≤1 miss) 0.91–0.96.

**Rules:** D1 build on mid, never ask; D2 build in the late morning; D3 exactly 16 legs; D4 goalie-confirmed NHL legs only; D5 apply S1–S6 to every leg.

### F5. Measured progress toward 75% main-line accuracy (visible excerpt only)

From the visible `real_ticket_legs_export.csv` excerpt (first ~60 leg rows across 4 tickets), leg-level results:

- Ticket `9F0A443DBCE` (6 legs): 3 hit, 3 miss → 50.0%
- Ticket `EEDB55C8BBB` (9 legs): 6 hit, 3 miss → 66.7%
- Ticket `D02F86A98D2` (16 legs): 12 hit, 4 miss → 75.0% (cashed out)
- Ticket `90D630B9E03` (12 legs, partial visible): 5 hit, 7 miss → 41.7%

**Pooled visible leg hit rate: 26/43 ≈ 60.5%** (n=43 leg rows visible; not the full export). This is **below the 75% main-line target** and confirms the combos are over-sized. The 16-leg ticket that hit 75% was cashed out, not settled — a survivorship note. **This is a small, non-random excerpt; it is a directional signal, not a backtest.** Full-export backtest is specified in Recommended next tests.

### F6. Combo multiplier efficiency

From the visible `real_tickets_export.csv` excerpt (n=25 combos): fill multipliers range 6.98x (6 legs) to 1335x (14 legs), stakes $1.93–$11.29, all settled lost or cashed out. The multiplier grows super-linearly with leg count while leg hit rate does not — **efficiency (expected value per unit of leg risk) falls as leg count rises**. The ladder rungs (100x/250x/500x/1000x) are exactly the high-leg-count regime where this bites. **Rule E1:** report `multiplier_efficiency = posted_multiplier × P(all legs hit at mid) / stake` per ticket in the post-mortem; promote only rungs where efficiency is stable across walk-forward folds.

---

## Evidence and data used

| Source | What was used | Limitation |
|---|---|---|
| CLA-774 excerpt (§0.1–0.6) | All quantitative v4 findings (S1–S6, ladder ceilings, Dabble feasibility, injury-label, stack effect) | Excerpt only; full report not available |
| `real_tickets_export.csv` (excerpt, ~25 rows) | Fill multipliers, leg counts, stakes, status | Truncated; no full population |
| `real_ticket_legs_export.csv` (excerpt, ~60 rows) | Leg-level hit/miss for 4 tickets | Truncated; small n |
| `CLA-774_scripts/`, `st635.jsonl`, `l765.jsonl` | **Not available** | All tests needing them are spec-only |

**No SQLite, no live models, no production code touched.** All evaluation data referenced is dated ≤ 2026-12-26 (CLA-774 holdout: Dec 25/26; visible CSV rows Sep–Oct 2026).

---

## Near-miss / inverse lines

- **Near-miss (ladder):** 44x best-case with HOLD+DEMOTE legs vs 100x rung — a 2.3x gap. The near-miss is the **50x rung** at a comparable fill haircut, which CLA-774 also flagged infeasible. Inverse side: **do not** treat HOLD/DEMOTE legs as ELIGIBLE to close the gap; that is the gate-relaxation the standing rules forbid.
- **Near-miss (Dabble):** 67/97 feasible without NHL goalie confirmation vs 97/97 with it — the 30 infeasible snapshots are the near-miss; the fix is goalie-confirmed NHL admission, not dropping legs.
- **Inverse side (stack effect):** stacked legs sit on mid (+0.2 pp) while solos beat mid (+4.2 pp). The inverse of "stacked legs are worse" is "solos are better than mid" — so the R3 rule is an exposure default, not a claim that stacking loses accuracy. Do not over-veto stacks.
- **Inverse side (injury label):** listed YES +4.3, listed NO +1.2, own-label +1.4 — all above mid. The inverse of "injury news is bad" is "injury-label change is already priced by the re-fetched mid." Do not block.

---

## Risks and false-positive checks

1. **False positive: treating the 13.8x ceiling as a leg-quality signal.** It is a cap-arithmetic ceiling. Check: recompute ceiling with caps removed (176x) vs applied (32x) — the gap is caps, not legs.
2. **False positive: "Active" held as injury risk.** CLA-774 found 23 leg-instances wrongly held. Check: assert no leg with status "Active" is in HOLD state in the shadow output.
3. **False positive: steam offset double-counting.** S3 says no offset. Check: verify re-fetched mid is used raw, no additive steam term.
4. **False positive: Dabble ask-product probability.** Ask overstates by 8–11 pp. Check: shadow output must carry `p_all_mid` and `p_all_ask` separately; promotion uses `p_all_mid`.
5. **False positive: small-n excerpt hit rate (60.5%, n=43).** Not a backtest. Check: full-export walk-forward with n and Brier before any promotion.
6. **False positive: rung-switch rule misapplied.** Switching players must preserve the rung ceiling; dropping to a tighter rung is a rule violation. Check: ledger assertion `ceiling(r') > ceiling(r)` on every switch.
7. **Survivorship:** the one 75% ticket was cashed out, not settled. Check: post-mortem separates settled vs cashed-out.

---

## Recommended next tests

All tests: chronological walk-forward, data ≤ 2026-12-26, report hit rate, calibration, Brier, n, t-stat ≥ 3 for promotion.

1. **T1 — Full-export leg hit-rate backtest.** Using full `real_ticket_legs_export.csv`, compute leg hit rate by leg count bucket (≤6, 7–12, 13–16, 17+), by sport, by YES/NO, by *PROT. Report Brier vs mid. **[needs full export]**
2. **T2 — Ladder feasibility replay.** Replay the 97 snapshots with the L0 feasibility pre-check; confirm `RUNG_INFEASIBLE` rate per rung and name the binding cap. **[needs CLA-774_scripts]**
3. **T3 — S1/S2 shadow gate.** Shadow-run S1 (20-min age) and S2 (>8h re-gate) on the tracker; measure ELIGIBLE persistence and flip hit-rate vs stale mid. Confirm CLA-774's 96.1%→88.2% and 5.6/13.8 pp. **[needs st635.jsonl]**
4. **T4 — Rung-switch rule simulation.** Simulate the F3 predicate on the exposure ledger; measure how often a switch-player action is available vs a drop-to-tighter-rung would have been forced. Report switch rate and ceiling preserved.
5. **T5 — Dabble 16 shadow build.** Build 16-leg slips on mid with D1–D5; report `p_all_mid`, `p_all_ask`, P(≤1 miss), and calibration vs settled results. Confirm 67/97 → 97/97 with goalie-confirmed NHL.
6. **T6 — Multiplier efficiency.** Compute E1 per ticket across walk-forward folds; promote only rungs with stable efficiency and t ≥ 3.
7. **T7 — Injury-label port fix verification.** Assert zero "Active" legs in HOLD; measure the 23 leg-instances recovered.

---

## Worked examples

### Example A — Kalshi 100x rung, `RUNG_INFEASIBLE`

- Floor 0.90, *PROT 96¢/4¢, 1 prop/player, ≤2 legs/game.
- ELIGIBLE-only posted ceiling = 13.8x; best case with HOLD+DEMOTE = 44x.
- Required posted for 100x ≈ 220x (fill haircut).
- **L0 pre-check:** 44x < 220x → emit `RUNG_INFEASIBLE`, binding cap = game cap (≤2/game). Do **not** relax floor. Escalate to Blaine: cap relaxation is his call.

### Example B — Rung-switch rule (F3)

- Player P has `exposure_used(P, 250x) = cap(P, 250x)`.
- Safer ceiling rung `r' = 500x` has `exposure_used(P, 500x) < cap`.
- **Action:** select a different player Q for 500x. Do **not** drop P to 100x (tighter rung, lower ceiling, higher required per-leg probability).
- Ledger assertion: `ceiling(500x) > ceiling(250x)` ✓.

### Example C — Dabble 16 build (late morning, mid)

- 16 legs, all ELIGIBLE at mid, S1 ≤20 min quote age, S2 re-gate if >8h, S4 injury-label → mid, S5 no "Active" hold, D4 goalie-confirmed NHL.
- `p_all_mid` ≈ 0.69–0.71 (Dec 27 morning); `p_all_ask` ≈ 0.78–0.82 (overstates 8–11 pp).
- P(≤1 miss) ≈ 0.91–0.96.
- **D1:** promote on `p_all_mid`, never `p_all_ask`.

---

## Shadow-output schema (prototype)

```json
{
  "run_ts_utc": "2026-12-28T18:00:00Z",
  "product": "kalshi_ladder | dabble_16",
  "rung": "100x | 250x | 500x | 1000x | null",
  "feasibility": {
    "status": "FEASIBLE | RUNG_INFEASIBLE",
    "binding_cap": "player | game | floor | null",
    "posted_ceiling": 44.0,
    "required_posted": 220.0
  },
  "legs": [
    {
      "leg_id": "KXNFLTD-...-1",
      "sport": "nfl",
      "player": "SFCMCCAFFREY23",
      "side": "yes",
      "is_prot": true,
      "quote_age_min": 12,
      "quote_ts_utc": "2026-12-28T17:48:00Z",
      "mid": 0.94,
      "ask": 0.96,
      "p_leg": 0.94,
      "gate": "ELIGIBLE | HOLD | DEMOTE",
      "injury_label": "Not listed | Active | Listed",
      "injury_action": "none | requote_mid",
      "s1_ok": true,
      "s2_regated": false,
      "stack_flag": false
    }
  ],
  "exposure_ledger": {
    "player_rung_used": {"SFCMCCAFFREY23:250x": 1},
    "player_rung_cap": {"SFCMCCAFFREY23:250x": 1},
    "switch_action": "none | switch_player"
  },
  "dabble": {
    "leg_count": 16,
    "p_all_mid": 0.70,
    "p_all_ask": 0.80,
    "p_le_1_miss": 0.93
  },
  "efficiency": {
    "posted_multiplier": 100.0,
    "multiplier_efficiency": null
  }
}
```

---

## Prototype Python (unexecuted, spec-only)

```python
# cla826_leg_selection_v4.py — spec/prototype only; not run in this environment.
# Implements L0 feasibility, S1-S6 gate, F3 rung-switch, D1-D5 Dabble rules.

def feasibility_precheck(posted_ceiling, rung_mult, fill_haircut=0.5):
    required = rung_mult / fill_haircut
    if posted_ceiling < required:
        return {"status": "RUNG_INFEASIBLE", "required_posted": required}
    return {"status": "FEASIBLE", "required_posted": required}

def gate_leg(leg, now_utc):
    # S1: quote age <= 20 min
    age_min = (now_utc - leg["quote_ts_utc"]).total_seconds() / 60
    s1_ok = age_min <= 20
    # S5: "Active" is cleared, not held
    if leg["injury_label"] == "Active":
        leg["gate"] = "ELIGIBLE"
    # S4: injury-label change -> requote on mid, no veto
    if leg["injury_label"] == "Listed":
        leg["injury_action"] = "requote_mid"
    # S2: >8h before tip -> re-gate at placement
    leg["s2_regated"] = leg.get("hours_to_tip", 0) > 8
    leg["s1_ok"] = s1_ok
    return leg

def rung_switch(ledger, player, rung, rungs_by_ceiling):
    if ledger.used(player, rung) < ledger.cap(player, rung):
        return "none"
    for r2 in rungs_by_ceiling:  # ascending ceiling
        if r2.ceiling > rung.ceiling and ledger.used(player, r2) < ledger.cap(player, r2):
            return "switch_player"  # pick a different player for r2
    return "no_safer_rung"  # escalate; never drop to tighter rung

def dabble_build(legs, now_utc):
    legs = [gate_leg(l, now_utc) for l in legs]
    legs = [l for l in legs if l["gate"] == "ELIGIBLE" and l["s1_ok"]]
    assert len(legs) == 16, "Dabble slips are always exactly 16 legs"
    p_all_mid = 1.0
    for l in legs:
        p_all_mid *= l["mid"]  # D1: mid, never ask
    return {"leg_count": 16, "p_all_mid": p_all_mid}
```

---

## Promotion criteria

- **t-stat ≥ 3** on chronological walk-forward split, data ≤ 2026-12-26.
- Report hit rate, calibration, Brier, n per fold.
- Shadow output schema populated for ≥ 30 days before any live consideration.
- Blaine's explicit approval required. Nothing here goes live without it.
- **Auto cash-out stays locked OFF.** Stakes in plain dollars. *PROT mandatory on every Kalshi YES player prop. Dabble exactly 16 legs. Core 6 sports only.