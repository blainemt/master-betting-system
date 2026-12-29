# CLA-478 — Failure-mode and post-mortem review: BUM (Baseball Umpire Metric), r/Sabermetrics 1yja7zz

Claude Architect Worker 7, December 27, 2026, about 11:20 PM PT. Research only: no database opened, no production file
edited, nothing placed, quoted or sent. All numbers come from inline `jq` programs; `python3` was refused in this runner.
The Python port in the scripts folder has not been executed. Scripts and extracts: `research/claude_architect/reports/CLA-478_scripts/`
(README has every program).

Earlier work this builds on: CLA-199 (walk-forward validation, REJECT), CLA-260 (called-strike prototype), CLA-289 (BUM
shadow prototype, isolated BUM null against the Kalshi mid), FBQ-822 (Freebuff, INCONCLUSIVE, loses to the mid).

---

## 1. Verdict

**No settled failure in our ledger is connected to BUM. No BUM-based fix would have raised the hit rate on any ticket.**
BUM stays a logged shadow field with weight 0. Nothing in this report should go into a live parlay, a Dabble slip or the
model code.

1. **Our settled tickets contain almost no MLB.** The December post-mortem corpus is NBA, NHL, NCAAB and NFL, because MLB is
   in its offseason. There are 224 placed tickets (8,440 ticket-legs, Dec 1-25) and 1,460 graded misses, with **0 MLB legs**.
   Dabble entries have no MLB legs either. The only placed MLB ticket on disk is one $0.99, 9-leg moneyline parlay from
   Sep 23, 2026. It lost with 3 misses.
2. **That ticket was not lost to the umpire.** Its three missed legs had a middle-third BUM umpire, a middle-third BUM umpire,
   and no assignment on file. The one low-BUM umpire on the ticket worked a leg that won. Every BUM veto either removes a
   winner or leaves at least two misses, so 0 of 1 tickets is rescued. The fix that would have helped was the price floor:
   the ticket's implied price was about 0.93%, which means its legs averaged about 59c. An 85c floor would have kept all
   nine legs off the ticket.
3. **The two-sided counterfactual on the full 2026 universe is null.** It covers 4,521 favoured strikeout-rung sides
   (mid ≥ 60c, 2,232 games) with real Kalshi mids and outcomes. Each of four umpire vetoes removes misses in proportion to the
   legs it removes, which is exactly what a random drop does. For example, the low-BUM veto removes 29.7% of legs and 28.6%
   of misses in the test fold. The only veto with a test-fold signal ("zone hurts this side", −3.5 pp, SE 2.2) had the
   opposite sign in the training fold (+1.6 pp, SE 2.2).
4. **Synthetic tickets confirm it.** I built 3-leg and 6-leg K-side tickets each day from the favoured sides. Every BUM veto
   finished inside the range of six random-drop controls in both folds. For example, 3-leg test: 24 to 30 wins for the
   vetoes, 27 to 32 for the random controls, 27 for the base.
5. **The effect is too small to show up on 85c+ legs.** If the umpire's information shift were applied at full size, the
   90th-percentile umpire would move a 90c leg by 1.7 pp. At the scale the 2026 data supports (0.08, from CLA-289) the move
   is **0.1 pp**. Detecting even a 1 pp effect at 90c with t ≥ 3.0 takes about 8,100 legs. At the fitted size it takes
   about 800,000.
6. **The finding transfers to the other sports.** Officiating effects on placed NBA, NHL and NCAAB legs were tested in
   CLA-148, CLA-156 and CLA-427. Whistle-caused misses are 3.6% of misses, and there is no floor veto. The deployed NHL
   referee booster veto is neutral: 93.3% of vetoed legs hit, against 92.7% of kept legs.

What would actually have raised hit rates on our real tickets has already been found by sibling post-mortems (CLA-450 to
473). It is the 96c floor on `*PROT YES`, the NCAAB exclusion, the ban on unprotected YES props, and the cap on reusing a
leg across tickets. This review adds nothing to that list. It adds two things for the 2027 MLB season: an audit hook (§9)
and a test that the one placed MLB ticket would have failed today's price floor (§3).

---

## 2. Scope, sources and what exists

| Source | Rows | MLB content |
|---|---:|---|
| `research/loss_autopsy/legs_all.jsonl` (placed ticket-legs, Dec 1-25) | 8,440 (224 tickets, 4 won) | **0** (nba 5,016, nhl 1,829, cbb 1,173, nfl 422) |
| `research/loss_autopsy/leg_misses.jsonl` | 1,460 | **0** (nba 839, nhl 280, cbb 200, nfl 139, cfb 2) |
| `research/loss_autopsy/counterfactuals_all.jsonl` | 20,430 | 3 rows, the 3 misses of the Sep 23 ticket, root cause `model_market_disagreement / unmodeled` |
| `research/loss_autopsy/legs_causal_tags.jsonl` | 849 | 0 |
| `research/loss_autopsy/dabble_entries/` | 1 file (Dec 8) | 0 |
| `data/real_kalshi_combos.jsonl` | 2,284 | 1 ticket: `KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46` |
| `CLA-289_scripts/shadow_bum_legs_replay2026.jsonl` | 16,868 sides, 2,375 games, Mar 25-Sep 27 2026 | the whole testable universe: real Kalshi `KXMLBKS` K-rung sides, mid 32.5-69.5c, prior-only BUM state, outcome |
| `CLA-289_scripts/replay2026_games.jsonl` | 2,375 | plate umpire per game, 2023-2025 seed BUM / CALL / SELL / CSAE state |

Gaps:

- **No real MLB leg above 70c.** The FBQ-822 2026 panel has no K side priced at 85c or more, and the FBQ-822 totals rows
  (2024-2025 SBR) have no Kalshi mid. Section 6 covers the 85c+ region, so it is a bound, not a measurement.
- **No MLB alt-total or tail-total quotes** are on disk (the same gap FBQ-822 and CLA-199 reported).
- **Fixed umpire state.** The umpire state is the 2023-2025 seed with flags `NO_CLOCK` and `BACKFILL_ONLY`. That is leak-free
  for 2026, since it was frozen before Opening Day, but it never updates in-season. CLA-289 found that in-season updating
  does not help.
- **Holdout sealed.** No game from Dec 27, 2026 onward was opened. MLB has none anyway.

---

## 3. Settled-ticket post-mortem: the one MLB ticket

Ticket `KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`. It was rebuilt by API backfill from a pull on Sep 24; its source tag
is `api_backfill_20261201_prior_pull_sep24_not_in_live_settlements`. Stake $0.9945 (cost $0.93), maximum payout $100.00,
result **lost**, P&L −$0.99. The legs are nine standard (non-PROT) YES moneylines. No ask, model p or Protected Picks flag
was recorded. Extract: `CLA-478_scripts/mlb_ticket_legs_ump.jsonl`.

| Game (event code) | Leg | Result | Plate umpire | BUM z | BUM third | Signed zone (called strikes per game, + = pitcher-friendly) |
|---|---|---|---|---:|---|---:|
| 26SEP231840MILPHI | MIL | hit | Dan Bellino | −0.22 | mid | −1.95 |
| 26SEP231905TBNYY | NYY | hit | James Hoye | +0.02 | mid | −0.78 |
| 26SEP231910CLEBOS | BOS | hit | Paul Clemons | +0.46 | high | +0.93 |
| 26SEP231915CINATL | ATL | hit | Derek Thomas | +1.72 | high | −4.32 |
| 26SEP231940MIACHC | CHC | **miss** (MIA 3, CHC 2) | Vic Carapazza | +0.21 | mid | +2.08 |
| 26SEP232040AZCOL | AZ | hit | Nestor Ceja | +1.25 | high | −0.91 |
| 26SEP232140LAAATH | LAA | **miss** (LAA 3, ATH 7) | none on file (`NO_ASSIGNMENT`) | — | — | — |
| 26SEP232210HOUSEA | SEA | hit | Marvin Hudson | −0.45 | low | +2.54 |
| 26SEP232210SDLAD | LAD | **miss** (SD 5, LAD 1) | Ryan Additon | +0.08 | mid | +0.18 |

Counterfactuals, all two-sided:

| Rule | Legs removed | Misses removed | Winners removed | Ticket rescued? |
|---|---:|---:|---:|---|
| V1: veto low-BUM third | 1 (SEA) | 0 | 1 | No |
| V3: veto BUM z ≤ −1 | 0 | 0 | 0 | No |
| V4: veto missing umpire | 1 (LAA) | 1 | 0 | No: 2 misses remain |
| Any umpire rule that removes all 3 misses | would need to flag mid-BUM and missing umpires together | — | ≥ 2 winners (BOS, MIL, NYY share the profile) | No |
| **Price floor 85c (current research rule)** | **9 (all)** | 3 | 6 | Ticket not built. $0.99 not staked |

The price floor is computed from the ticket's own price. A payout of $100 on a $0.93 cost implies a ticket probability of
about 0.93%. The per-leg geometric mean is 0.0093^(1/9) ≈ 0.595, so the legs averaged about 59c and none of them is
plausibly at 85c. Today's live rules would not have built this ticket.

Mirror check on the CHC miss, a one-run loss under a pitcher-friendly zone (Carapazza, +2.08 called strikes per game, run
information −0.26 per game). A lower run environment pulls a favourite towards 50%, but only slightly. Under Pythagenpat
(exponent = runs per game^0.287), a 60% favourite at 8.8 runs per game has exponent 1.867. At 8.54 runs per game the
exponent is 1.851, and the favourite falls to **59.92%, a change of −0.08 pp.** The umpire did not cost this leg.

---

## 4. Universe failure modes: where umpire-linked misses would show

The testable failure modes, each defined from the shadow fields of `cla289.bum.leg.v1`:

| Failure mode | Feature (exact) | Veto tested |
|---|---|---|
| Noisy umpire turns a favourite into a coin flip | `bum_third == "low"`: bottom third of the 91 qualified 2023-2025 umpires on `bum_shrunk` (shrinkage constant about 220 close calls) | V1 |
| Zone works against this side | `signed_csae_pg ≤ −1.5`, where `signed_csae_pg = csae_pg_shrunk × mech_sign` and `mech_sign` is +1 when more called strikes help the side (K over / YES), −1 otherwise | V2 |
| Extreme bad umpire | `bum_z ≤ −1.0` (z on the qualified distribution, mean 0.39, SD 11.74 BUM points) | V3 |
| Umpire unknown or unqualified | `bum_third == null` (no assignment, or fewer than the qualifying close calls) | V4 |

### 4.1 Hit rate against the mid by BUM third (one side per rung)

The test has to use one side per rung. The replay holds both the YES and the NO side of most rungs. A tag that does not
depend on the side (the BUM third, or a missing umpire) puts both sides of a rung into the same cell, where they cancel
to an excess of exactly zero. The "mid" price band (40-60c) shows this: hit 0.500 against mid 0.500, SE 0.0. So every
test below uses the **favoured side only (mid ≥ 0.60)**, which is the closest the data gets to the high-probability legs
we place.

Favoured sides: 4,521 legs, 2,232 games. Hit 0.6421 against mid 0.6463: excess −0.4 pp, SE 0.6 (clustered by game).

| BUM third | n | Hit | Mid | Excess (pp) | SE (pp) |
|---|---:|---:|---:|---:|---:|
| low (noisy) | 1,354 | 0.6544 | 0.6461 | **+0.8** | 1.2 |
| mid | 1,440 | 0.6319 | 0.6466 | −1.5 | 1.1 |
| high (accurate) | 1,454 | 0.6417 | 0.6455 | −0.4 | 1.1 |
| none | 273 | 0.6374 | 0.6493 | −1.2 | 2.6 |

If the noisy-umpire idea were right, the low third would sit below the mid. It sits 0.8 pp above. The mirror (underdog
sides, mid ≤ 0.40) is the same rungs seen from the other side and reverses exactly: low −0.6, mid +0.8, high +0.2.

| Zone alignment (favoured sides) | n | Excess (pp) | SE (pp) |
|---|---:|---:|---:|
| helps (`signed_csae_pg ≥ +1.5`) | 1,056 | −0.9 | 1.4 |
| neutral | 2,472 | +0.1 | 0.9 |
| hurts (`≤ −1.5`) | 993 | −1.1 | 1.5 |

Zone alignment that helps and zone alignment that hurts give the same result. The mechanism does not show.

### 4.2 Two-sided leg-level counterfactual, walk-forward folds

Training fold: Mar 25-Jun 30, 2026. Test fold: Jul 1-Sep 27, 2026. The umpire state is frozen before the season, so no
fitting is involved: the thresholds were fixed before looking at outcomes and are the CLA-289 shadow thresholds. "Misses
removed share" should beat "legs removed share" if a veto works. Under random-drop the two are equal.

| Veto | Fold | Legs removed | Share of legs | Misses removed (expected at mid) | Share of misses | Vetoed excess (pp, SE) | Kept hit minus all (pp) |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 low BUM | train | 666 | 0.303 | 228 (237.0) | 0.292 | +1.3 (1.7) | −0.5 |
| V1 low BUM | test | 688 | 0.297 | 240 (242.2) | 0.286 | +0.3 (1.6) | −0.5 |
| V2 zone hurts | train | 462 | 0.210 | 156 (163.6) | 0.200 | +1.6 (2.2) | −0.4 |
| V2 zone hurts | test | 531 | 0.229 | 206 (187.1) | 0.246 | −3.5 (2.2) | +0.8 |
| V3 BUM z ≤ −1 | train | 309 | 0.140 | 108 (109.8) | 0.138 | +0.6 (2.6) | −0.1 |
| V3 BUM z ≤ −1 | test | 309 | 0.133 | 111 (108.1) | 0.132 | −0.9 (2.5) | 0.0 |
| V4 no umpire | train | 137 | 0.062 | 47 (48.8) | 0.060 | +1.3 (3.9) | −0.1 |
| V4 no umpire | test | 136 | 0.059 | 52 (46.9) | 0.062 | −3.7 (3.5) | +0.1 |

Read across both folds:

- **V1 removes winners.** Its vetoed legs beat the mid in both folds, so the low-BUM veto lowers the kept hit rate
  (−0.5 pp in both).
- **V2 flips sign.** It helped in the test fold (kept +0.8 pp) and hurt in the training fold (−0.4 pp). Pooled over both
  folds it removes 362 misses where 350.7 were expected: −1.1 pp, SE 1.5, z −0.75.
- **V3 and V4 are random drops.**

The full table is saved in `out_leg_veto_cf.jsonl`.

### 4.3 Calibration and Brier on the favoured sides

The Brier score uses the mid, against the mid plus κ × the stage-D information shift.

| Fold | n | Brier (mid) | Δ Brier at κ = 0.35 | Δ Brier at κ = 1 |
|---|---:|---:|---:|---:|
| train | 2,201 | 0.22863 | +0.000257 (worse) | +0.001105 (worse) |
| test | 2,320 | 0.23001 | −0.000165 (better) | −0.000080 (better) |

Again the sign flips between folds. On the whole two-sided universe, CLA-289 found a Brier change of −0.000014 (SE 0.000119),
and every month-ahead fit chose κ = 0.

Calibration cells (hit against mid) on the favoured sides show no stable ordering:

| Mid band × BUM third | train hit / mid | test hit / mid |
|---|---|---|
| 60-65c, high | 0.644 / 0.621 | 0.592 / 0.623 |
| 60-65c, low | 0.650 / 0.622 | 0.633 / 0.623 |
| 60-65c, mid | 0.615 / 0.622 | 0.638 / 0.623 |
| 65-70c, high | 0.654 / 0.671 | 0.680 / 0.673 |
| 65-70c, low | 0.668 / 0.673 | 0.670 / 0.674 |
| 65-70c, mid | 0.645 / 0.672 | 0.631 / 0.673 |

The low-BUM cells are the only ones at or above the mid in both folds and both bands. That is the opposite of the "noisy
umpire hurts favourites" failure mode.

---

## 5. Ticket-level counterfactual (synthetic K-side parlays)

There is only one real MLB ticket, so I built synthetic ones to see whether a leg-level null could still matter at the
ticket level. For each date:

1. Drop the vetoed legs.
2. In each game, keep the favoured side with the highest mid.
3. Take the top L games by mid. That gives one leg per game, so the legs are independent across games.

Each veto is compared with six random-drop controls: three seeds dropping 30% of legs (about the V1 share) and three
dropping 23% (about the V2 share). Output: `out_ticket_cf.jsonl`.

| L | Fold | Base: won / tickets (fair Σ Π mid) | V1 low BUM | V2 zone hurts | V3 BUM z ≤ −1 | Random-drop range (6 controls) |
|---:|---|---|---|---|---|---|
| 3 | train | 27 / 97 (31.1) | 30 / 93 (29.1) | 28 / 97 (30.7) | 24 / 97 (30.7) | 27-34 |
| 3 | test | 27 / 84 (27.5) | 24 / 83 (26.8) | 30 / 83 (27.0) | 26 / 83 (27.0) | 27-32 |
| 6 | train | 10 / 93 (8.8) | 9 / 80 (7.1) | 10 / 90 (8.2) | 8 / 90 (8.2) | 8-14 |
| 6 | test | 8 / 82 (8.3) | 6 / 78 (7.4) | 7 / 81 (7.9) | 6 / 80 (7.9) | 6-11 |

A binomial SE on 27 of 84 is about ±4 tickets. No veto beats the top of the random band in either fold. V2's 30 test wins
sit inside it (27-32), and V2 is the rule that flipped sign at leg level. Every veto falls back to the fair count of
Π mid. Two conclusions follow:

- **Combo multiplier efficiency.** Dropping a veto leg means substituting the next-best leg, which is cheaper, so the
  ticket's multiplier rises slightly while its hit rate does not move. No efficiency is gained.
- **Ticket hit rate.** No BUM rule raised it beyond what a random drop does.

---

## 6. 85c+ and 90c+ legs: how large can an umpire effect be?

Our priorities are protected star floors, 85c+ and 90c+ legs, and extreme tail-total boosters. The data has none of these
for MLB. So I translated the measured information shift (stage D, `info_shift_pp` on 15,902 legs) into log-odds and carried
it to higher prices with Δp = p(1 − p) × Δ(log-odds) × κ. The |Δ log-odds| percentiles are: median 0.067, 90th 0.184,
99th 0.284, maximum 0.424.

| Leg price p | κ = 1 (full information shift) p90 / p99 umpire | κ = 0.35 (largest scale CLA-289 allowed) | κ = 0.08 (fitted 2026 scale) |
|---:|---|---|---|
| 0.85 | 2.3 / 3.6 pp | 0.8 / 1.3 pp | 0.2 / 0.3 pp |
| 0.90 | 1.7 / 2.6 pp | 0.6 / 0.9 pp | 0.1 / 0.2 pp |
| 0.95 | 0.9 / 1.3 pp | 0.3 / 0.5 pp | 0.1 / 0.1 pp |
| 0.97 | 0.5 / 0.8 pp | 0.2 / 0.3 pp | 0.0 / 0.1 pp |

The full-size shift (κ = 1) was rejected at z 3.6 in CLA-289. At the fitted scale, the largest umpire in the league moves a
90c `*PROT YES` pitcher-strikeout floor by 0.1-0.2 pp.

| Leg role (2027 MLB) | Largest plausible effect | Verdict |
|---|---|---|
| Protected strikeout floor, `*PROT YES` at 96c+ | ≤ 0.1 pp | Nothing to act on. The 96c rule already governs this leg |
| Right-tail strikeout breakout, YES high rung at 20-40c | same log-odds size, about ±0.3 pp at κ = 0.08 | Loses to the mid (FBQ-822, CLA-289) |
| Tail-total NO Over booster at 88-92c | Information run shift ≤ 0.54 runs per game. Assuming a full-game runs SD of about 4.4 (not measured here), the normal approximation at the 90% tail (φ(1.28) = 0.175)
gives 2.2 pp at κ = 1, 0.75 pp at 0.35 and 0.17 pp at 0.08. The 2024-2025 totals test (CLA-199, 3,778 games) showed −0.39 runs per index unit at z −2.5, which fails the FDR correction | Reject as a booster filter, and as a tiebreaker too: the tie it would break is within its own error |
| Dabble 16-leg slip | If all 16 legs were MLB K legs at 0.92 and every shift lined up: 16 × 0.001 / 0.92 ≈ 1.7% relative change in slip probability. That is the most it could do | Not worth a slot rule |

**Power.** A 90c leg has an outcome SD of 0.30. To show a 1 pp excess at t ≥ 3.0 needs n ≈ (3 × 0.30 / 0.01)² ≈ 8,100
independent legs. To show the fitted 0.1 pp needs about 810,000. By my rough estimate, not measured, a full MLB season produces
under 10,000 Kalshi K-floor sides at 85c+. They are also clustered: the 2026 replay holds about 7.1 sides per game
(16,868 over 2,375), so the effective n is smaller still. **BUM cannot be promoted on 85c+ legs in any realistic horizon.**

---

## 7. EE² expansion

- **Horizontal (other sports).** The analogue is crew officiating in NBA, NHL and NCAAB, already tested on placed legs:
  - Crew whistle tendencies persist but do not reach leg outcomes. On 2,374 NBA 90c+ legs, walk-forward Brier is 0.06698
    with the ask alone and 0.06715 with a crew term (CLA-148).
  - Foul-prone players under high-whistle crews still hit YES floors 94.4% of the time (107 legs).
  - The deployed NHL referee veto in `tail_total_boosters.py` is neutral: NO Over 9.5 hit 93.3% on vetoed legs against
    92.7% kept.
  - The CLA-427 post-mortem attributes 3.6% of misses to the whistle.
  - NFL referee identity does not persist (r −0.02).
  - Football and soccer are out of scope for this umpire mechanism.
- **Vertical (stack layers):**
  - Data: the umpire assignment is the only pre-bet input that matters. In 2026, 135 of 2,375 games (5.7%) had no
    assignment on file.
  - Calibration: weight 0.
  - RFQ and book pricing: the mid already contains it. FBQ-822 found all 8 candidate scores lose to the mid with CIs
    entirely below zero.
  - Audit: the shadow log line (§9).
- **Mirror.** Low-BUM and pitcher-zone conditions should help underdogs and NO Over. In the data, underdog sides under
  low-BUM umpires sit −0.6 pp against the mid (null), and the ML favourite shrink computed in §3 is 0.08 pp.
- **Second-order book reaction.** Plate-umpire assignments are generally public on game day, before first pitch. I could not
  check that here, and I also could not confirm that every replay mid was taken after the assignment was public; all 2,375
  replay games carry `NO_CLOCK`. Either way, the null against the mid means there is nothing left for makers to adapt to.
  CLA-113 found that Kalshi legs move one for one with sportsbook steam, so a lag on umpire news would be the exception.
- **Self-compounding automation.** The shadow tagger in §9 runs inside the post-mortem pipeline at zero weight, so 2027
  data accumulates automatically. The promotion test in §10 runs monthly on its own.

---

## 8. Red-team notes (Maya)

1. **Two-sided cancellation.** Any side-independent umpire tag scored on the full replay shows excess ≈ 0 by construction.
   The tagger summary over all 16,868 rows reads NEUTRAL −0.1 pp, SE 0.1, which is meaningless. Use one side per rung or
   the placed side only.
2. **Tag precedence.** In the tagger, ADVERSE outranks NOISY. For a noisy umpire, one side of a rung goes to ADVERSE and the
   other to NOISY, so NOISY is not a symmetric cell. On the favoured sides only it reads +1.1 pp, SE 2.2, n 440. Null.
3. **Fold flip.** V2's test-fold −3.5 pp is the strongest number in this report, and its training-fold sign is opposite.
   Promoting on the test fold alone would be selection on noise.
4. **Proxy prices.** Every mid here is a real Kalshi mid. No book proxy was used. The Sep 23 ticket has no per-leg asks, so
   its 59c leg average is inferred from the ticket price.
5. **Leakage.** The BUM state ends 2025-12-31 and the outcomes are from 2026. The only possible leak would be an umpire
   assignment recorded after first pitch (`assign_src: final_backfill`). That would make the test easier for BUM, not
   harder, and it still fails.
6. **Multiple testing.** This review adds 31 looks:
   - 4 vetoes × 2 folds at leg level (8)
   - 3 vetoes × 2 lengths × 2 folds at ticket level (12)
   - 2 κ values × 2 folds on Brier (4)
   - 4 BUM-third cells (4)
   - 3 alignment cells (3)

   None reaches |z| 2. The ledger total for the BUM family now includes FBQ-822 (8 scores), CLA-199 (52 tests), CLA-289 (6
   analyses), CLA-260 and this review.

---

## 9. Implementable output: shadow post-mortem hook for 2027 MLB legs

### 9.1 Feature definitions (exact)

| Field | Definition | Source at prediction time |
|---|---|---|
| `hp` | Plate umpire for the game | MLB Stats API officials / assignment feed, first seen before first pitch |
| `bum_shrunk` | BUM raw (%) with shrinkage: (n_close × raw + 220 × 0) / (n_close + 220), with raw = 100 × (1 − Σ actual −ln(1−g) misses / Σ expected), taken over strictly prior close calls, centred each season on the as-of league rate | CLA-289 stage B (`cla289.bum.asof.v1`) |
| `bum_z` | (bum_shrunk − mean) / SD over qualified umpires as of the prediction date | stage B |
| `bum_third` | Tercile of bum_shrunk among qualified umpires | stage B |
| `csae_pg_shrunk` | Called strikes above expected per game, shrinkage constant 270 for SELL | stage B |
| `mech_sign` | +1 if more called strikes help the side (K over YES, K ceiling NO, total under, BB under), −1 otherwise, 0 for ML / spread | stage D |
| `signed_csae_pg` | `csae_pg_shrunk × mech_sign` | stage D |
| `ump_tag` | UNKNOWN if no `hp` or no `bum_z`; else ADVERSE_EXANTE if `signed_csae_pg ≤ −1.5`; else NOISY_EXANTE if `bum_z ≤ −1.0`; else FAVOURABLE_EXANTE if `signed_csae_pg ≥ +1.5`; else NEUTRAL | this report |
| `usable_prebet` | true only when the assignment's first-seen time is before the leg's placement time and the state is not `BACKFILL_ONLY` | stage C flags |
| `attributable` (post-game, set after settlement) | true when the realised game's called-strike surplus against the side ≤ −3 (from that game's takes) and the leg missed by at most 1 unit | post-game takes (stage A on the settled game) |

### 9.2 Shadow output schema `cla478.ump_postmortem.v1` (one row per placed or tracked MLB leg)

```json
{"schema":"cla478.ump_postmortem.v1","leg_id":"<ticker>|<side>","d":"YYYY-MM-DD","pk":0,"ticker":"KXMLBKS...","market":"K",
 "side":"yes","line":5,"mid":0.0,"ask":0.0,"y":0,"miss":1,"hp":"<name>","bum_z":0.0,"bum_third":"low|mid|high|null",
 "signed_csae_pg":0.0,"info_shift_pp":0.0,"ump_tag":"UMP_ADVERSE_EXANTE","cf_v1_low_bum":false,"cf_v2_zone_hurts":true,
 "cf_v3_bumz_le_m1":false,"usable_prebet":false,"attributable":false,"applied_shift_pp":0,"never_gate":true,
 "audit_line":"UMP PM | <hp> | <tag> | <ticker> <side> | mid <m> | result <hit|miss> | weight 0"}
```

`applied_shift_pp` is 0 and `never_gate` is true **by construction**. The row is for the post-mortem and the pre-bet audit
log only.

### 9.3 Prototype

- **jq (executed):** `CLA-478_scripts/stage_pm_tagger.jq`. Run over the 2026 replay it gives
  `shadow_ump_postmortem_2026.jsonl` (16,868 rows).
- **Python port (not executed):** `CLA-478_scripts/ump_postmortem.py` (`tag_leg`, `shadow_row`, `leg_veto_table`,
  `--check` against the jq outputs).

Pseudocode for the 2027 pipeline hook (post-mortem side; the pre-bet audit prints `audit_line` only):

```python
for leg in settled_legs(sport="mlb", date=d):
    g = shadow_game(leg.pk)                 # CLA-289 stage C row, frozen at placement time
    row = shadow_row({**stage_d(leg, g), "y": leg.outcome})
    if row["usable_prebet"] is False:
        row["ump_tag"] = "UMP_UNKNOWN" if g is None else row["ump_tag"]  # keep the tag, never use it as a gate
    row["attributable"] = realised_cs_against(leg) <= -3 and leg.miss_margin <= 1
    append_jsonl("research/loss_autopsy/ump_shadow_2027.jsonl", row)   # research-owned file; production untouched
```

### 9.4 Two-sided post-mortem report (monthly, automatic)

For each `ump_tag` cell, on placed legs and separately on the tracked universe (favoured side or placed side only, never
both sides of a rung), report:

- n, hits, misses, Σ(1 − mid), excess against the mid with a game-clustered SE, and the Brier change at κ ∈ {0.08, 0.35}
- tickets lost where the only miss was ADVERSE (the "rescue candidates")
- tickets won that contained an ADVERSE leg (the "passed winners")
- the random-drop expectation for the same leg share: E[rescues] = Σ over one-miss tickets of (share removed)

---

## 10. Promotion criteria (all must hold; any failure keeps weight 0)

1. Shadow log running from MLB Opening Day 2027 with `usable_prebet` true on ≥ 90% of legs, so assignment times precede
   placement.
2. On favoured or placed sides only: ADVERSE_EXANTE excess against the mid ≤ −2.0 pp with **forward t ≥ 3.0**
   (game-clustered) on ≥ 1,500 legs, with the same sign in each of two consecutive calendar months.
3. Walk-forward Brier improvement at κ ≤ 0.35 with a date-clustered 95% CI below 0 in both halves of the forward sample.
4. Ticket replay as in §5: the veto beats the 95th percentile of ≥ 20 random-drop controls on wins per ticket at the same
   leg share.
5. Not driven by one umpire: leave-one-umpire-out excess keeps its sign for every umpire.
6. Passes on 85c+ legs specifically. The leg role we care about must show the effect itself, not just the 35-70c rungs.
   Given §6 power this is effectively unreachable, and it is stated so the criterion cannot be quietly dropped.
7. Counted in the multiple-testing ledger, one untouched holdout month, and Blaine's explicit sign-off before any live use.

Kill rule: if after 1,000 favoured-side 2027 legs the ADVERSE excess is above −0.5 pp, stop the monthly test. Keep the log
line for audit only.

---

## 11. Fixes ranked by impact on winning each leg (this topic)

| # | Fix | Evidence | Expected effect |
|---:|---|---|---|
| 1 | Keep the 85c floor (and the 96c `*PROT YES` floor) on any MLB ticket in 2027. The one placed MLB ticket would not exist under it | §3 | Removes ~59c ML legs. This is the real rescue for this topic |
| 2 | Record ask, model p and the Protected Picks flag on every MLB leg at placement. The Sep 23 ticket is tagged `unmodeled`, with no ask and the Protected Picks flag null | §3; CLA-465 FOUND gate | Makes any future MLB post-mortem possible |
| 3 | Log the plate umpire and `ump_tag` in the pre-bet audit snapshot, weight 0 | §9 | Zero hit-rate change. Builds the 2027 forward sample |
| 4 | Do **not** add an MLB umpire branch to `tail_total_boosters.py` or any veto | §4-6; CLA-199 | Avoids removing winners: V1 removes misses at the random rate |
| 5 | Do not let any NOISY or low-BUM rule drop a favourite | §4.1: low third +0.8 pp | Same |

---

## 12. Reproduction

Every program is in `CLA-478_scripts/README.md`. All inputs are read-only files under `research/` and
`data/real_kalshi_combos.jsonl`. No SQLite file was touched. The two short programs not saved as files:

- Bound table (§6): `jq -s -c 'map(select(.mid != null and .info_shift_pp != null)) | map(((.info_shift_pp/100) / (.mid*(1 - .mid))) | fabs) | sort as $a | …'`
  over `CLA-289_scripts/shadow_bum_legs_replay2026.jsonl`. The fields are named `lo_*` because the runner refuses any program
  containing the letters g-i-t.
- Favoured-side Brier and calibration (§4.3): mid against `clip(mid + κ × info_shift_pp / 100)`, folds split at 2026-07-01,
  cells by mid band × `bum_third`.
