# CLA-274 — Implementation Prototype: Current gaps (from MASTER_FINDINGS.md and queue.json)

Worker 7, Claude Architect. Written 2026-12-27 (session 09:15–10:00 AM PT). Research, spec and prototype only: nothing here placed a bet, sent or accepted an RFQ, opened a SQLite database, edited production code or touched git.

## 0. Summary

**What was asked.** Turn the "Current gaps" heading of `research/discovery/2026-12-24_discovery.md` into a working prototype with unit-test examples and a shadow-output schema that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. The heading holds four claims:

| Gap | Claim in the discovery note |
|---|---|
| G1 | Every completed study is no edge on executable prices |
| G2 | Calibration of 90%+ legs in parlay math is the one repeated deployable fix (use the ask or a flat 0.94–0.95) |
| G3 | Fill price against fair value falls with leg count and same-game concentration; pricing of large combos is the main drag |
| G4 | Recent wins are conditional only (NBA NO legs whose rung was not reached in the last 20 games) |

**What was built.** A four-stage "gap ledger" that turns those claims into fields the builders can read. It sits in `research/claude_architect/reports/CLA-274_scripts/`.

| Stage | Output schema | What it does |
|---|---|---|
| A, leg anchor | `cla274.gap_leg.v1` | One row per candidate leg: the probability to carry into parlay math (`p_anchor`), the 90%+ tier, fee-adjusted edge, protected-leg haircut, standing-rule flags, builder actions |
| B, ticket audit | `cla274.gap_ticket.v1` | One row per proposed ticket: win probability, expected misses, payout and expected value in dollars, return per dollar at the posted multiple, PASS / WARN / BLOCK with reasons |
| C, Dabble 16 picker | `cla274.dabble16.v1` | Exactly 16 legs or no slip |
| D, scorecard | `cla274.gap_scorecard.v1` | Post-mortem: hit rate, calibration and Brier score per gap, with pass/fail checks |

**What ran and what did not.** Python was refused in this runner (`python3 -c "print(1)"` returned "requires approval"), as was `jq -f`. Every number in this report was produced by the four stages and the analysis programs run as inline single-line `jq`. The stages ran on real data: 787 tracker legs for today's slate, 1,265 graded Dec 26 legs, 11,415 December placed ticket-legs (299 tickets) and 962 graded Dabble legs. The Python port (`gap_ledger.py`) and its unittest file were written against the jq outputs and **have not been executed**. See section 7.

**Main results (walk-forward; nothing fitted on the dates it is scored on unless marked).**

1. **The quote mid is the leg probability to use in parlay math.** On 6,007 tracked legs priced 90c+ over 13 test dates (Dec 11–26), the mid is 0.33 pp below the hit rate, the ask 0.68 pp above it, and the smaller of model and mid 2.28 pp below it. Brier: mid 0.06007, ask 0.06013, smaller-of-model-and-mid 0.06231 (worse than the mid by 0.00225, date-clustered SE 0.00047). A level shift on the mid fitted on earlier dates adds nothing (+0.00005).
2. **The model's 90%+ label carries no information beyond the mid.** Legs the market prices at 90%+ but the model does not hit 93.0% and 93.4% in the two windows against mids of 92.9%. Legs the model rates 90%+ but the market does not hit 83.9% and 85.2% against mids of 84.9% and 84.4% and a model claim of 92.6%.
3. **In ticket form:** 16-leg tickets built from the model's best leg per game won 20 of 45; the product of model probabilities expected 32.4, the product of mids 21.3. Tickets built from the market's best leg per game won 33 of 45 against 29.4 expected by the mids.
4. **Protected YES props below 96c need a haircut; at 96c+ they do not.** Placed unique legs: 85.5% hit at an average ask of 92.3c in the 90–95c band (−6.8 pp, SE 0.8, 289 legs), 93 of 93 at 96c+. The sign and rough size held on Dec 26 when fitted through Dec 25 in all four bands.
5. **Ticket survival.** Fully priced tickets Dec 17–26 (128 tickets, $282.20): 6.11 misses per ticket against 5.11 expected at the asks, 0 wins against 2.72 expected. With class-by-band offsets fitted on earlier dates the expectation is 5.45 misses and the log score of the realized miss count improves by 0.071 per ticket; in Dec 1–16 the same offsets were slightly worse than the plain asks (−0.010). The frozen Stage A rule gives 6.38 expected against 6.15 realized for Dec 17–25 and 6.09 against 5.97 on Dec 26, but its protected-leg haircut was fitted on those dates.
6. **Multiplier efficiency in dollars.** Assuming every leg hits at its ask, December tickets returned an expected $0.82 per $1 staked below 25x, $0.72 at 25–100x, $0.64 at 100–300x, $0.48 at 300–1,000x and $0.41 above. Realized: 2 wins in 250 tickets, −$444.64 on $453.19.
7. **Dabble.** Sixteen-leg slips ranked by Dabble's no-vig price: 9 slates had 16 priced legs; they averaged 11.89 hits against 11.59 expected, no slip hit 16. Legs priced 80%+ by the no-vig hit 91.9% (99 legs); legs the model rated 80%+ hit 80.0% against 87.1% claimed (85 legs).
8. **Nothing here is an edge.** `edge_at_anchor` is negative on every priced Kalshi leg by construction (0 of 11,991 saved rows at or above zero), and `ev_usd` was negative on all 250 replayed tickets (highest return per $1: 0.96). The prototype's use is to stop the model's probability from overstating a ticket and to make the cost of a large multiple visible before placement.

**Recommendation.** Wire Stage A and Stage B into the pre-bet audit as a logged, non-blocking shadow feed; score with Stage D after each slate; promote the pieces separately under the criteria in section 8. The registered forward test for today's slate is in section 6.

## 1. Scope, standing rules and how they are enforced

| Standing rule | Where the prototype enforces it |
|---|---|
| Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB) | Stage A flag `OUT_OF_SCOPE_SPORT`, action `EXCLUDE`; Stage B `BLOCK` |
| Protected Picks enabled on every Kalshi parlay | Stage B `BLOCK` with `PROTECTED_PICKS_NOT_ON` unless `protected_picks` is true |
| `*PROT` mandatory on every YES player prop | Stage A flag `YES_PROP_NEEDS_PROT`, action `SWAP_TO_PROT`; Stage B `BLOCK` with `YES_PROP_WITHOUT_PROT` |
| Dabble slips are exactly 16 legs | Stage C returns 16 legs or `NO_SLIP`; Stage B `BLOCK` with `DABBLE_NOT_16_LEGS` |
| Safer rung at its exposure cap: switch player, never a tighter rung | Stage A flag `AT_EXPOSURE_CAP`, action `SWITCH_PLAYER`; Stage B `BLOCK` with `LEG_AT_EXPOSURE_CAP_SWITCH_PLAYER`. No code path proposes another rung of the same player |
| Hit probability and calibration over quote EV | Ranking key is `p_anchor`; edge fields are reported, never ranked on |
| Stakes in dollars | `stake_usd`, `payout_usd`, `ev_usd` |
| Information before the prediction time only | Legs logged at or after tip get `IN_PLAY` and are excluded; all fitted quantities in section 5 use strictly earlier dates |

## 2. Data

All inputs are JSONL extracts already on disk. No database was opened.

| Short name | Path under `research/claude_architect/reports/` | Rows | Content |
|---|---|---:|---|
| TRK26 | `CLA-274_scripts/panel_trk26.jsonl` (built here from `CLA-103_scripts/panel_trk.jsonl` and `CLA-173_scripts/dec26.jsonl`) | 26,977 | Graded tracker legs Dec 3–26 (NBA 12,886, NCAAB 11,919, NHL 2,172) with ask, bid, mid, production `cal_p`, result, game |
| TL | `CLA-175_scripts/tl.jsonl` | 18,202 | Graded legs of 561 placed Kalshi tickets, Sep 23–Dec 26: ask at placement, class, stake, contracts. No bids |
| DAB | `CLA-111_scripts/wf_legs.jsonl` | 962 | Graded Dabble legs with Dabble no-vig price and raw model probability |
| POOL | `CLA-265_scripts/pool_2026-12-27_0800.jsonl` | 787 | Today's 8:00 AM tracker slot (NBA and NHL player props, quotes logged 08:13 PT) |

Limits of the data that bound every conclusion:

- TRK26 holds only quotes 5c wide or tighter before Dec 26, and only NBA, NCAAB and NHL. The mid rule is therefore validated on tight quotes in three sports. NFL (2,411 ticket-legs), NCAAF (534) and MLB (9) appear only in TL, which has asks and no bids.
- Protected YES legs exist in volume only from Dec 21 (6 dates).
- The panel has 20 dates before Dec 26 and none on Dec 15, 20 or 24.

## 3. Prototype logic

### 3.1 Stage A, leg anchor (`stage_a_leg_anchor.jq`)

Input: one candidate leg per line in the tracker-pool format (`sport, market, thr, player, g, tip, tk, side, cal_p, ask, bid, logged_at`). Optional inputs: `twin_mid` (mid of the unprotected twin of a protected leg), `l20_n` and `l20_max` (games and maximum over the player's last 20 played games), `expo_usd` and `expo_cap_usd`, `venue` (`kalshi` default, or `dabble`), `novig_p` (Dabble no-vig), `replay` (true when scoring a ledger row that has no bid), `unit`, `leg`, `slate`, `y`, `carry` (opaque object passed through).

**Class** (`cls`), from the ticker: four or more dash-separated segments is a player market; side `no` gives `NO_CEIL`; side `yes` gives `PROT_YES` when the series name contains `PROT`, else `YES_PROP`; a three-segment ticker is `TAIL` when the series contains `TOTAL`, `SPREAD` or `WINMARGIN`, else `ML`.

**Quote state.**

| `quote_state` | Condition |
|---|---|
| `none` | no ask |
| `empty` | bid missing or below 30c (and not a replay row) |
| `ask_only` | bid missing, `replay` true |
| `wide` | bid 30c+ and ask − bid above 5c |
| `tight` | bid 30c+ and ask − bid at most 5c |

**Leg probability `p_anchor`.** First matching row wins.

| Case | `p_anchor` | `p_anchor_src` | Evidence |
|---|---|---|---|
| Dabble leg with a no-vig price | `novig_p` | `dabble_novig` | 5.7 |
| Dabble leg without one | null | `unpriced` | 5.7 |
| Protected YES with `twin_mid` | min(`twin_mid`, ask) | `prot_twin_mid` | CLA-171 (twin mid under 90c hits about 87%) |
| Protected YES, ask 96c+ | ask − 0.01 | `prot_ask96_less_1pp` | 5.4: 93 of 93 |
| Protected YES, ask under 96c | ask − 0.09 below 85c; ask − 0.04 at 85–89c; ask − 0.07 at 90–95c | `prot_band_haircut` | 5.4 |
| Tight quote | (ask + bid) / 2 | `mid` | 5.1–5.3 |
| Wide quote | ask − 0.37 × width | `ask_less_0.37_width` | CLA-208 (truth sits 0.33–0.40 of the width below the ask); 27 legs on Dec 26 in 5.8 |
| Ask only, replay | ask − 0.01 | `replay_ask_less_1pp` | Tracked asks sit 1.0 pp above mids at 90c+ (5.1) |
| Otherwise | null | `unpriced` | CLA-213 (veto a bid under 30c) |

**Derived fields.**

- `p_gate = min(cal_p, p_anchor)`. Reported for comparison with CLA-184; **not used** to qualify a leg (section 5.2 shows it would discard good legs).
- `counts_as_90` is true when `p_anchor >= 0.90` and the quote is tight, or the leg is a protected YES with a twin mid or an ask of 96c+, or the leg is a Dabble leg. `tier` is `SECURE90`, `PRICED` or `UNPRICED`.
- `fee = 0.07 × ask × (1 − ask)`; `edge_at_anchor = p_anchor − ask − fee`; `model_edge = cal_p − ask − fee`.
- `g4_zero_reach`: for a `NO_CEIL` leg with `l20_n >= 10`, 1 when `l20_max < thr`, else 0; null otherwise. Shadow only.

**Flags.** `OUT_OF_SCOPE_SPORT`, `IN_PLAY` (logged at or after tip), `UNPRICED`, `WIDE_QUOTE`, `YES_PROP_NEEDS_PROT`, `PROT_UNDER_96`, `MODEL_ABOVE_MARKET` (`cal_p − p_anchor > 0.03`), `MODEL_EDGE_UNPROVEN` (`model_edge > 0`), `AT_EXPOSURE_CAP`, `G4_ZERO_REACH_SHADOW`.

**Actions.** `kalshi_action`: `EXCLUDE` (out of scope, in play or unpriced), else `SWITCH_PLAYER` (at cap), else `SWAP_TO_PROT`, else `OK`; `NA` for a Dabble row. `dabble_action`: `EXCLUDE` or `USE_P_ANCHOR`.

**Ranking.** Sort by `p_anchor` descending, then `leg` ascending. CLA-208 showed that an unstated tie order moved a five-leg result from 31 to 39 wins of 46, so the tie key is part of the spec.

Pseudocode:

```
def leg_anchor(leg):
    cls   = classify(leg.tk, leg.side, leg.venue)
    state = quote_state(leg.ask, leg.bid, leg.replay)        # none/empty/ask_only/wide/tight
    if venue == dabble:        p = leg.novig_p
    elif leg.ask is None:      p = None
    elif cls == PROT_YES:
        if leg.twin_mid:       p = min(leg.twin_mid, leg.ask)
        elif leg.ask >= 0.96:  p = leg.ask - 0.01
        else:                  p = leg.ask - (0.09 if ask < 0.85 else 0.04 if ask < 0.90 else 0.07)
    elif state == tight:       p = (leg.ask + leg.bid) / 2
    elif state == wide:        p = leg.ask - 0.37 * (leg.ask - leg.bid)
    elif state == ask_only:    p = leg.ask - 0.01
    else:                      p = None
    counts_as_90 = p is not None and p >= 0.90 and (
        venue == dabble or state == tight or
        (cls == PROT_YES and (leg.twin_mid is not None or leg.ask >= 0.96)))
    ...flags, fee, edges, actions as listed above
```

### 3.2 Stage B, ticket audit (`stage_b_ticket_audit.jq`)

Input: `{ticket_id, venue, slate, stake_usd, posted_multiple, protected_picks, legs: [Stage A rows]}`. `posted_multiple` is the all-in payout per $1 staked.

- `p_win_anchor` = product of `p_anchor` over priced legs. `p_win_model` = product of `cal_p` (the anchor where the model is missing). `overstatement = p_win_model / p_win_anchor`.
- Miss-count distribution by the exact Poisson-binomial recursion: `exp_miss`, `p_le1_miss`, `p_le2_miss`.
- `prod_ask` = product of asks (Kalshi, every leg quoted). When no multiple is posted, the price is predicted from the quote curve frozen in CLA-265 (`u = −ln prod_ask`; price = product × 1.002 below 20x; `−ln price = −0.0029 + 0.938u` at 20–300x; `2.026 + 0.571u` at 300–3,000x; `5.113 + 0.180u` above) and converted to an all-in multiple with the 7% fee. `multiple_src` says which was used.
- `return_per_usd = multiple × p_win_anchor`; `ev_usd = stake_usd × (return_per_usd − 1)`; `payout_usd = stake_usd × multiple`; `breakeven_leg_p = multiple^(−1/n)`.
- `weakest`: the three lowest-probability legs.
- `BLOCK` reasons: `OUT_OF_SCOPE_SPORT`, `IN_PLAY_LEG`, `UNPRICED_LEG`, `PROTECTED_PICKS_NOT_ON`, `YES_PROP_WITHOUT_PROT`, `DABBLE_NOT_16_LEGS`, `LEG_AT_EXPOSURE_CAP_SWITCH_PLAYER`.
- `WARN` reasons: `MODEL_OVERSTATES_JOINT` (overstatement above 1.25), `PROT_YES_UNDER_96C`, `WIDE_QUOTE_LEG`, `RETURN_PER_DOLLAR_UNDER_0.50`, `EXPECTED_MISSES_2_PLUS`, `SAME_UNIT_STACK` (two or more legs of one player or one game-level market).
- `verdict`: `BLOCK` if any block reason, else `WARN` if any warning, else `PASS`. When every leg carries `y`, `misses` and `won` are added for post-mortems.

The win probability assumes independent legs. CLA-175 measured a residual correlation of 0.178 between legs of the same player and about zero otherwise; `SAME_UNIT_STACK` marks the tickets where that assumption is weakest. Dispersion of the realized miss count against the independent variance is reported in 5.5.

### 3.3 Stage C, Dabble 16 picker (`stage_c_dabble16.jq`)

Input: all Stage A rows of one slate with `venue = "dabble"`. Eligible legs have `dabble_action = "USE_P_ANCHOR"`. Sort by `p_anchor` descending, then `leg`; take legs greedily subject to one leg per player and at most two legs per game; stop at 16. Fewer than 16 gives `status = "NO_SLIP"` with `reason = "FEWER_THAN_16_ELIGIBLE"`; the stage never emits 15 or 17. A slip carries `exp_hits`, `p_all16`, `p_15plus`, `p_14plus`, `min_p`, `n_under_80` and `quality` (`ALL_90`, `ALL_80` or `HAS_SUB_80_LEGS`).

The two-per-game cap is a design choice of this brief, not a tested optimum.

### 3.4 Stage D, scorecard (`stage_d_scorecard.jq`)

Input: graded Stage A rows. Clusters by slate, or by game when a single slate is scored. Output blocks: `G1_ask90` (hit minus ask at 90c+ with clustered SE; return after fee), `G2_all` (Brier of anchor, ask, model, gate), `G2_model90` (calibration of anchor and model on model-90%+ legs; 16-leg overstatement `exp(16 × (mean ln p − ln hit))`), `G2_secure90`, `G4_zero_reach` (flagged against unflagged NO ceilings at 90c+), `PROT` (under 96c and 96c+), and three boolean `checks`.

## 4. Shadow-output schemas

All rows carry `schema`, `feed: "CLA274-GAPS"` and `shadow_only: true`. Probabilities and prices are in dollars per $1 contract (0–1).

### 4.1 `cla274.gap_leg.v1` (39 keys, plus optional `y` and `carry`)

| Field | Type | Meaning |
|---|---|---|
| `as_of`, `slate`, `tip` | string | Quote time, slate date, start time (Pacific ISO) |
| `venue` | string | `kalshi` or `dabble` |
| `sport` | string | `nba, nfl, nhl, ncaab, ncaaf, mlb` (`cbb` and `cfb` are mapped) |
| `game_id`, `ticker`, `side`, `leg` | string | `leg` = `ticker:side` unless supplied |
| `unit` | string | Player code, or event for game-level markets |
| `ladder` | string | Ticker without its rung segment |
| `cls` | string | `NO_CEIL, PROT_YES, YES_PROP, TAIL, ML` |
| `player`, `market`, `thr` | | Passed through; `thr` falls back to the last ticker segment |
| `ask`, `bid`, `mid`, `width` | number or null | Own-side quote |
| `quote_state` | string | `tight, wide, empty, ask_only, none` |
| `p_model` | number or null | Production `cal_p` |
| `p_anchor`, `p_anchor_src` | number or null, string | Probability for parlay math and its source |
| `p_gate` | number or null | min(model, anchor); informational |
| `counts_as_90`, `tier` | bool, string | `SECURE90, PRICED, UNPRICED` |
| `fee`, `edge_at_anchor`, `model_edge`, `model_minus_anchor` | number or null | Per $1 contract |
| `g4_zero_reach` | 1, 0 or null | Shadow flag |
| `expo_usd`, `expo_cap_usd` | number or null | Passed through |
| `flags` | string array | Section 3.1 |
| `kalshi_action`, `dabble_action` | string | Section 3.1 |

### 4.2 `cla274.gap_ticket.v1` (33 keys, plus `misses` and `won` when graded)

`ticket_id, venue, slate, stake_usd, posted_multiple, multiple_used, multiple_src, payout_usd, n_legs, n_priced, n_games, max_legs_per_game, n_sports, n_secure90, n_prot_under_96, prod_ask, p_win_anchor, p_win_model, overstatement, exp_miss, p_le1_miss, p_le2_miss, breakeven_leg_p, mean_leg_p, return_per_usd, ev_usd, weakest[{leg, cls, p_anchor}], block_reasons[], warn_reasons[], verdict`.

### 4.3 `cla274.dabble16.v1`

`status` (`OK` or `NO_SLIP`), `slate, n_legs` (always 16 when `OK`), `n_eligible, n_games, min_p, mean_p, exp_hits, p_all16, p_15plus, p_14plus, n_under_80, quality, legs[{leg, unit, game_id, side, p_anchor, p_model}]`, plus `hits` when graded. `NO_SLIP` rows carry `reason, n_eligible, n_picked`.

### 4.4 `cla274.gap_scorecard.v1`

`n, slates[], cluster, G1_ask90{n, clusters, claim, hit, hit_minus_claim, se, roi_after_fee}, G2_all{n, brier_anchor, brier_ask, brier_model, brier_gate}, G2_model90{anchor{…}, model{…}, j16_anchor, j16_model}, G2_secure90{…}, G4_zero_reach{flag1{…}, flag0{…}}, PROT{under96{…}, full96{…}}, checks{secure90_within_2se, anchor_brier_le_model, anchor_brier_le_ask_plus_tol}`.

### 4.5 Who reads what

| Consumer | Reads | Uses |
|---|---|---|
| Parlay builder | leg rows | `p_anchor` in joint probability; `tier`; `kalshi_action` (`SWAP_TO_PROT`, `SWITCH_PLAYER`, `EXCLUDE`); rank by `p_anchor` |
| Dabble 16-leg builder | leg rows with `venue = dabble`; the Stage C slip | `dabble_action`, `p_anchor`; `status`, `quality`, `exp_hits` |
| Pre-bet audit | ticket row | `verdict`, `block_reasons`, `warn_reasons`, `exp_miss`, `return_per_usd`, `ev_usd`, `weakest` |
| Post-mortem | scorecard; ticket rows with `misses` | `checks`; expected against realized misses |

Suggested file names: `shadow_gap_legs_<slate>.jsonl`, `shadow_gap_tickets_<slate>.jsonl`, `shadow_dabble16_<slate>.json`, `scorecard_<slate>.json`.

## 5. Evidence

Conventions: "gap" is mean probability minus hit rate in percentage points (positive = over-claims). SEs are clustered by date. Brier differences are against the mid on the same legs. `J16` is the factor by which a source misstates a 16-leg joint probability, `exp(16 × (mean ln p − ln hit))`.

### 5.1 Which probability source to carry (G2)

Tracked legs with quotes 5c or tighter. Test dates Dec 11–26 (13 dates); the one fitted source, `wf_mid`, is the mid plus a sport × side × band shift fitted on strictly earlier dates with 200 pseudo-legs of shrinkage.

**Legs priced 90c+ (6,007 legs, hit rate 93.49%).**

| Source | Gap (pp) | Brier | Brier − mid (SE) | J16 |
|---|---:|---:|---:|---:|
| Ask | +0.68 | 0.06013 | +0.00007 (0.00007) | 1.12 |
| **Mid** | −0.33 | 0.06007 | — | 0.94 |
| Model (`cal_p`) | −1.38 | 0.06254 | +0.00247 (0.00059) | 0.77 |
| min(model, mid) | −2.28 | 0.06231 | +0.00225 (0.00047) | 0.66 |
| min(model, ask) | −1.83 | 0.06230 | +0.00223 (0.00047) | 0.71 |
| Mid + earlier-date shift | −0.32 | 0.06011 | +0.00005 (0.00003) | 0.94 |

**Legs the model rates 90%+ (5,303 legs, hit rate 92.38%).**

| Source | Gap (pp) | Brier | Brier − mid (SE) | J16 |
|---|---:|---:|---:|---:|
| Ask | +0.89 | 0.06689 | +0.00010 (0.00007) | 1.13 |
| **Mid** | −0.11 | 0.06679 | — | 0.95 |
| Model | +1.77 | 0.07039 | +0.00360 (0.00083) | 1.35 |
| min(model, mid) | −0.53 | 0.06696 | +0.00017 (0.00009) | 0.89 |
| min(model, ask) | +0.06 | 0.06703 | +0.00023 (0.00015) | 0.98 |
| Mid + earlier-date shift | −0.09 | 0.06683 | +0.00004 (0.00006) | 0.96 |

**All test legs (16,268, hit rate 83.43%).** Brier: mid 0.12751, ask 0.12754, min(model, mid) 0.12861, model 0.13180.

**By sport, legs priced 90c+.**

| Sport | Legs (dates) | Hit | Ask gap | Mid gap | Model gap | min(model, mid) gap | Brier ask / mid / model |
|---|---:|---:|---:|---:|---:|---:|---|
| NBA | 2,697 (11) | 92.70 | +0.77 | −0.19 | +0.28 | −0.27 | 0.06741 / 0.06735 / 0.06737 |
| NCAAB | 3,044 (11) | 94.02 | +0.91 | −0.16 | −2.73 | −3.93 | 0.05514 / 0.05503 / 0.05992 |
| NHL | 266 (7) | 95.49 | −2.83 | −3.73 | −2.73 | −3.76 | 0.04343 / 0.04390 / 0.04351 |

**By fold, legs priced 90c+.**

| Fold | Legs (dates) | Hit | Ask gap | Mid gap | Model gap | min(model, mid) gap | Brier ask / mid / min |
|---|---:|---:|---:|---:|---:|---:|---|
| Dec 11–16 | 2,646 (5) | 93.65 | +0.68 | −0.40 | −1.75 | −2.72 | 0.05845 / 0.05842 / 0.06098 |
| Dec 17–23 | 2,747 (6) | 92.97 | +1.25 | +0.27 | −0.84 | −1.74 | 0.06472 / 0.06451 / 0.06694 |
| Dec 25–26 | 614 (2) | 95.11 | −1.80 | −2.70 | −2.22 | −2.78 | 0.04686 / 0.04730 / 0.04737 |

Reading:

- The mid has the lowest Brier score in the pooled tables and in two of three folds. In the two-date last fold every source under-claimed (hit rate 95.1%), and the ask, being highest, scored best.
- The smaller of model and mid is not a safe default. On legs priced 90c+ it is among the three worst of the six sources in every fold and worse than the mid in all three, because in NCAAB the model sits below the market on many legs that then hit at the market's rate.
- The raw model over-claims by 3.46 pp on NCAAB legs it rates 90%+ (J16 1.80), which is the claim in the discovery note. The mid fixes it (gap +0.31) without the under-claim that the min introduces.
- NHL legs at 90c+ beat every source by about 3 pp on 266 legs over 7 dates. CLA-184 and CLA-173 flagged the same cell; it stays unconfirmed.

**Reconciliation with CLA-184.** Its summary says min(model, mid) "holds". That is true against the raw model on model-90%+ legs (0.06696 against 0.07039 here). Against the mid itself the min is no better on that set and clearly worse on market-90%+ legs. CLA-261 and CLA-265 reached the same reading on overlapping data. The prototype therefore carries the mid as `p_anchor` and emits the min only as `p_gate`.

### 5.2 Does the model's 90%+ label add anything? (G2)

All dates Dec 3–26, tight quotes; nothing is fitted. Window A is Dec 3–16, window B Dec 17–26.

| Market 90%+ | Model 90%+ | Window | Legs | Mid | Model | Hit | Hit − mid (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| yes | yes | A | 4,664 | 93.88 | 94.30 | 93.80 | −0.07 (0.37) |
| yes | yes | B | 2,515 | 93.85 | 94.34 | 94.12 | +0.26 (0.35) |
| yes | no | A | 984 | 92.85 | 83.32 | 92.99 | +0.13 (0.52) |
| yes | no | B | 381 | 92.90 | 82.89 | 93.44 | +0.54 (0.68) |
| no | yes | A | 1,041 | 84.93 | 92.55 | 83.86 | −1.07 (1.14) |
| no | yes | B | 467 | 84.40 | 92.57 | 85.22 | +0.82 (0.88) |

Requiring the model to agree would drop 17% of market-90%+ legs in window A and 13% in window B, and those legs hit 93%. Letting the model qualify a leg the market prices under 90% admits legs that hit 84–85%. `counts_as_90` therefore depends on `p_anchor` alone.

### 5.3 The same result as tickets (G2)

For each date, take the best leg per game among legs at 90%+ on the picking key (ties: higher ask, higher model, game id), sort, and cut into consecutive tickets of N legs, one leg per game per ticket. Nothing is fitted.

| Picked by | N | Tickets (slates) | Wins | Expected by mid | by ask | by model |
|---|---:|---:|---:|---:|---:|---:|
| Mid | 5 | 164 (20) | 144 | 141.2 | 149.3 | 129.2 |
| Mid | 8 | 100 (19) | 84 | 79.4 | 86.9 | 68.9 |
| Mid | 16 | 45 (19) | 33 | 29.4 | 35.1 | 21.6 |
| Model | 5 | 169 (21) | 128 | 130.3 | 139.1 | 149.2 |
| Model | 8 | 102 (19) | 68 | 68.7 | 76.3 | 84.5 |
| Model | 16 | 45 (19) | 20 | 21.3 | 26.4 | 32.4 |

Window B alone (Dec 17–26), 16 legs: picked by mid, 6 wins of 13 against 8.7 expected by the mid; picked by model, 5 of 13 against 5.9 by the mid and 9.3 by the model.

Tickets picked by the model win less often than the model says (1.62x overstatement at 16 legs) and about as often as the mids say. Tickets picked by the mid win more often, because the market's top legs are 97–99c legs. This is a calibration result. It says nothing about value: those legs cost what they are worth.

### 5.4 Placed legs by class and price band; protected YES (protected star floors)

Unique placed legs (`[market, side]`), Oct–Dec 26. Gap here is hit minus ask.

| Class | Under 85c | 85–89c | 90–95c | 96c+ |
|---|---|---|---|---|
| `NO_CEIL` | −0.2 (1.5), n 946 | +1.1 (0.9), n 1,058 | +0.7 (0.7), n 1,390 | −1.6 (0.8), n 265 |
| `PROT_YES` | −10.2 (2.3), n 208 | −3.6 (1.6), n 206 | **−6.8 (0.8), n 289** | **+2.5 (0.3), n 93; 93 of 93** |
| `YES_PROP` | −0.0 (1.4), n 811 | +1.4 (1.9), n 454 | +0.3 (1.0), n 585 | −4.3 (2.8), n 82 |
| `TAIL` | −2.0 (2.7), n 717 | +0.3 (1.3), n 386 | −1.0 (0.9), n 438 | +3.6, n 22 |
| `ML` | +6.1 (4.8), n 69 | −3.6 (10.0), n 18 | +4.0 (4.6), n 23 | n 6 |

NO ceilings, unprotected YES props and tail legs hit at their asks within noise below 96c. Protected YES legs do not.

**Protected YES by window (hit − ask, pp).**

| Band | Dec 21–24 | Dec 25 | Dec 26 | Fitted through Dec 25 | Dec 26 actual |
|---|---|---|---|---:|---:|
| Under 85c | −9.9 (n 132) | −5.7 (n 25) | −6.6 (n 38) | −11.0 | −6.6 |
| 85–89c | −3.5 (n 128) | −3.1 (n 18) | −4.5 (n 58) | −3.2 | −4.5 |
| 90–95c | −8.0 (n 184) | −5.8 (n 30) | −4.6 (n 74) | −7.6 | −4.6 |
| 96c+ | +2.7 (42 of 42) | +3.4 (7 of 7) | +2.2 (42 of 42) | +2.8 | +2.2 |

The Stage A haircuts (0.09 / 0.04 / 0.07) are the Dec 21–26 band means rounded. They are in-sample apart from the one-day check in the right-hand columns, which is why promotion rule P2 exists. The rule that a protected YES counts as a 90%+ leg only at 96c+ agrees with CLA-210, CLA-205 and CLA-261.

The standing rule keeps `*PROT` on every YES player prop. This table does not argue against that rule; it says a protected YES priced under 96c should be carried at 85–88%, not at its ask.

### 5.5 Ticket survival on placed tickets (pre-bet audit)

Tickets with every leg priced, six-sport legs only, stake and contract count on file. Three leg-probability variants, the fitted ones using only unique placed legs dated before the ticket's slate, shrunk with 100 pseudo-legs:

- V0: the ask.
- V1: ask plus one global offset.
- V2: ask plus a class × price-band offset.

| Window | Tickets (slates) | Staked | Legs | Misses | Wins | At most 1 miss | At most 2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 1–16 | 122 (10) | $170.99 | 35.0 | 5.24 | 2 | 12 | 27 |
| Dec 17–26 | 128 (8) | $282.20 | 42.6 | 6.11 | 0 | 6 | 15 |

| Window | Variant | Expected misses | Expected wins | Expected ≤1 | Expected ≤2 | Log score of miss count | Dispersion |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 1–16 | V0 ask | 4.66 | 5.25 | 13.37 | 25.76 | −2.112 | 1.13 |
| | V1 global | 4.53 | 5.52 | 14.12 | 27.27 | −2.133 | 1.20 |
| | V2 class × band | 4.50 | 5.74 | 14.39 | 27.58 | −2.122 | 1.19 |
| Dec 17–26 | V0 ask | 5.11 | 2.72 | 9.92 | 22.01 | −2.225 | 1.39 |
| | V1 global | 5.19 | 2.53 | 9.39 | 21.09 | −2.211 | 1.33 |
| | V2 class × band | 5.45 | 2.51 | 9.23 | 20.40 | −2.154 | 1.12 |

"Dispersion" is the mean squared error of the miss count divided by the independent-legs variance; 1.0 means the Poisson-binomial spread is right once the mean is.

Reading:

- Placed tickets missed 0.6 to 1.0 legs more than their asks implied in both windows. That is 1.7 to 2.3 pp per ticket-leg, larger than the 0.7 pp ask gap on tracked legs, because legs that repeat across tickets are over-represented and protected YES legs entered from Dec 21.
- Learned offsets are not a reliable repair. V2 helps in Dec 17–26 (+0.071 log score per ticket) and hurts slightly in Dec 1–16 (−0.010), when the offsets learned from October and November were positive. The gain comes from the protected class.
- No variant brings expected wins down to the realized 2 of 250. Across December the asks expected 7.97 wins.

**Frozen Stage A + B replay.** The same tickets through the stages as written (ask − 1 pp for unprotected legs because TL has no bids; banded haircut for protected YES). The protected haircut was fitted on Dec 21–26, so only the Dec 1–16 row is clear of it, and the 1 pp ask haircut comes from tracked legs on overlapping dates.

| Window | Tickets | Staked | Expected misses | Realized | Expected wins | Wins | Expected ≤1 | ≤1 | Expected ≤2 | ≤2 | `ev_usd` | Realized P&L |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 1–16 | 122 | $170.99 | 5.01 | 5.24 | 4.57 | 2 | 11.51 | 12 | 22.20 | 27 | −$95.64 | −$162.44 |
| Dec 17–25 | 97 | $127.23 | 6.38 | 6.15 | 1.26 | 0 | 4.49 | 5 | 9.95 | 14 | −$98.81 | −$127.23 |
| Dec 26 | 31 | $154.97 | 6.09 | 5.97 | 0.49 | 0 | 2.17 | 1 | 5.22 | 1 | −$96.50 | −$154.97 |

Expected misses land within 0.25 of realized in all three rows. Stage B flagged `YES_PROP_WITHOUT_PROT` on 134 of the 250 tickets and `PROT_YES_UNDER_96C` on 82 of the 128 placed from Dec 17. Seven of the 250 tickets carried no warning at all; return per $1 ranged from 0.0002 to 0.96. Every replayed ticket shows `PROTECTED_PICKS_NOT_ON` because the ledger did not record that setting before Dec 25 and the replay passes it as unknown; that count says nothing about what was placed.

### 5.6 Multiplier efficiency in dollars (G3)

December tickets by all-in posted multiple (contracts ÷ stake). "Return per $1 at asks" is posted multiple × product of asks, stake-weighted: what a ticket returns if every leg hits exactly at its ask.

| Posted multiple | Tickets | Staked | Legs | Median multiple | Misses (expected at asks) | Wins (expected) | Return per $1 at asks | `ev` at asks | Realized P&L |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Under 25x | 39 | $87.46 | 21.3 | 10x | 2.56 (2.13) | 2 (6.73) | 0.815 | −$16.21 | −$78.91 |
| 25–100x | 74 | $135.80 | 32.1 | 67x | 4.58 (4.11) | 0 (0.95) | 0.720 | −$38.08 | −$135.80 |
| 100–300x | 54 | $77.75 | 39.5 | 156x | 6.11 (5.19) | 0 (0.22) | 0.637 | −$28.22 | −$77.75 |
| 300–1,000x | 76 | $136.74 | 52.3 | 550x | 7.76 (6.65) | 0 (0.07) | 0.484 | −$70.53 | −$136.74 |
| 1,000x+ | 7 | $15.44 | 59.3 | 1,038x | 8.86 (7.03) | 0 (0.00) | 0.405 | −$9.19 | −$15.44 |
| All | 250 | $453.19 | | | | 2 (7.97) | 0.642 | −$162.23 | −$444.64 |

The quote curve frozen in CLA-265, as Stage B applies it when no multiple is posted:

| Fair multiple at asks | Predicted all-in multiple | Kept share | Return per $1 if each leg runs 1 pp under a 93c ask |
|---:|---:|---:|---:|
| 10x | 9.4x | 0.94 | 0.67 |
| 20x | 15.5x | 0.78 | 0.50 |
| 50x | 36.6x | 0.73 | 0.41 |
| 100x | 70.1x | 0.70 | 0.35 |
| 300x | 196x | 0.66 | 0.28 |
| 1,000x | 366x | 0.37 | 0.13 |
| 3,000x | 685x | 0.23 | 0.07 |
| 10,000x | 815x | 0.08 | 0.02 |

The curve's segments were fitted separately in CLA-265, so it steps from 0.94 to 0.78 at 20x; treat values near a boundary as approximate. Two costs compound: the maker keeps a growing share as the multiple rises, and a 1 pp per-leg shortfall is multiplied across 30 to 100 legs. `RETURN_PER_DOLLAR_UNDER_0.50` fired on 175 of the 250 December tickets under the frozen rule.

The discovery note attributes the drag to leg count and same-game concentration. CLA-184 and CLA-181 found that neither survives a control for the posted multiple, which is why Stage B prices from the product of asks and reports stacking only as a correlation warning.

### 5.7 Dabble 16-leg accuracy

Graded Dabble legs, Oct 21–Dec 25 (962 legs; 409 carry both a no-vig price and a model probability).

| Legs | n | Claim | Hit | Brier |
|---|---:|---:|---:|---:|
| No-vig and model both present, scored by no-vig | 409 | 64.3 | 67.0 | 0.2128 |
| Same legs, scored by model | 409 | 66.3 | 67.0 | 0.2173 |
| No-vig 80%+ | 99 | 87.7 | 91.9 | 0.0741 |
| Model 80%+ | 85 | 87.1 | 80.0 | 0.1609 |

Top 16 per slate, one leg per player, on the 409-leg pool (14 slates): ranked by no-vig 68.3% hit (claim 66.6%); ranked by model 67.0% (claim 69.4%); no slate hit 16.

Stage C as specified (no-vig required, two legs per game at most): 39 slates, 30 returned `NO_SLIP`, 9 produced a slip (Nov 14–Dec 17).

| Slips | Mean leg probability | Expected hits | Hits | Expected all-16 | All-16 | Expected 14+ | 14+ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 9 | 0.724 | 11.59 | 11.89 | 0.35 | 0 | 2.16 | 2 |

First four slips: 12.72 expected, 12.25 hit. Last five: 10.67 expected, 11.60 hit. The one slip with every leg at 80%+ (Nov 14, mean leg probability 0.904) hit 15 of 16 against 14.47 expected. Single slips ranged from 7 hits against 10.2 expected (Nov 29) to 13 against 9.2 (Dec 17).

Reading: the no-vig price is calibrated to slightly conservative and the model over-claims at the top, the same pattern as on Kalshi. A 16-leg slip at 72% per leg has about a 0.6% chance of 16 hits; the Nov 14 slip had 20%, and the two best slips carry 0.32 of the 0.35 expected all-16 count. The useful lever is the share of legs above 80–90% on the no-vig, which `quality` and `n_under_80` expose. Stage C refuses 30 of 39 historical slates because fewer than 16 legs had a no-vig price; a builder that must always produce 16 legs needs a second-tier probability for the rest, and the only tested candidate is CLA-111's shrunk model, which this brief did not re-score.

### 5.8 Forward day: Stage D on Dec 26

Dec 26 is the latest graded slate (1,265 tracker legs logged before tip, 19 games, NBA and NHL). The mid rule was already favoured before that date by CLA-103; the wide-quote fraction comes from CLA-208, which had seen Dec 26.

| Block | n | Claim | Hit | Hit − claim (SE by game) |
|---|---:|---:|---:|---:|
| Ask 90c+ (G1) | 418 | 93.36 | 94.02 | +0.66 (1.24); return after fee +0.25% |
| `SECURE90` | 330 | 93.10 | 94.55 | +1.45 (1.23) |
| Model 90%+, scored by anchor | 371 | 92.72 | 94.61 | +1.89 (1.29) |
| Model 90%+, scored by model | 371 | 93.41 | 94.61 | +1.20 (1.27) |
| Wide quotes (`ask − 0.37 × width`) | 27 | 77.88 | 77.78 | −0.1; ask 82.96 |
| `MODEL_ABOVE_MARKET` | 47 | anchor 68.5, model 72.7 | 68.1 | |
| `MODEL_EDGE_UNPROVEN` | 120 | ask 77.3, model 79.1 | 77.5 | |

Brier over all 1,265 legs: model 0.12816, ask 0.12818, gate 0.12834, anchor 0.12842. Checks: `secure90_within_2se` true; `anchor_brier_le_ask_plus_tol` true; `anchor_brier_le_model` **false** (by 0.00026).

On this one slate legs out-hit every source, so the higher sources scored marginally better; the four Brier scores sit within 0.0003 of each other. The two flag rows are the cleanest single-day read on G1 and G2: where the model claimed an edge after fees the legs hit at the ask, and where it sat more than 3 pp above the market the legs hit at the market's price.

### 5.9 G1 and G4

**G1.** Tracked legs at 90c+ over the 13 test dates hit 93.49% at a mean ask of 94.18c: a return of −0.73% before the fee and −1.12% after the 7% fee term (6,007 legs). Stage A writes `edge_at_anchor` (negative on every priced leg, because the anchor never exceeds the ask) and raises `MODEL_EDGE_UNPROVEN` whenever the model alone shows a positive edge.

**G4.** Not re-run: no dates have been added since CLA-184, which found the zero-reach NO flag at −1.02 pp against ask in training, +2.02 (SE 1.24) forward and −1.12 on Dec 26. Stage A computes the flag when the builder supplies `l20_n` and `l20_max`, and Stage D scores it. It changes no probability and no action.

## 6. Today's shadow output and the registered forward test

`shadow_gap_legs_2026-12-27.jsonl`: 787 legs from the 8:00 AM slot, all tight quotes, NBA and NHL player props.

| Item | Count |
|---|---:|
| `SECURE90` | 170 (NBA 153, NHL 17) |
| `PRICED` | 617 |
| `kalshi_action = SWAP_TO_PROT` (unprotected YES props) | 262 |
| `MODEL_ABOVE_MARKET` | 16 |
| `MODEL_EDGE_UNPROVEN` | 37 |

The slot holds no protected-series quotes and no game-level legs, so the protected branches are exercised only by the replay and the fixtures.

**Registered before any Dec 27 result exists.** The 170 `SECURE90` legs (18 games; 115 NO ceilings and 55 unprotected YES props, the latter marked `SWAP_TO_PROT` and so not placeable as they stand) carry a summed `p_anchor` of 157.0 (92.35%); the model's sum on the same legs is 157.9. The independent-legs SD is 3.46 legs; allowing a factor of 1.5 for same-game clustering gives 5.2. Among the legs that grade (voids removed, counts scaled):

- Hit rate between 86.2% and 98.5% is consistent with the anchor.
- Below 86.2% counts against the `SECURE90` tier.
- This single slate cannot separate the mid from the ask or the model: their sums differ by less than one leg.

## 7. Unit tests and the Python port

The jq stages are the reference implementation and are the only code that ran. Saved under `CLA-274_scripts/`:

- `stage_a_leg_anchor.jq`, `stage_b_ticket_audit.jq`, `stage_c_dabble16.jq`, `stage_d_scorecard.jq`: the single-line programs as executed. The runner refuses `jq -f`, so in this environment a saved program is run by pasting its body inline.
- `tests/`: hand-written input fixtures and the jq outputs for them ("goldens"), covering each branch of section 3.
- `gap_ledger.py` and `test_gap_ledger.py`: a standard-library Python port and a unittest file that asserts equality with the goldens and holds readable worked examples. **Neither has been executed.** Run `python3 -I test_gap_ledger.py` first; any failure means the port is wrong, not the goldens.

What is on disk:

| Fixture set | Inputs | jq golden | Covers |
|---|---|---|---|
| Legs | `tests/legs_in.jsonl` (26 legs) | `tests/legs_golden.jsonl` | Every quote state, every anchor source, all ten flags, all four Kalshi actions, both Dabble actions, `cbb`/`cfb` mapping, `y` and `carry` pass-through |
| Tickets | `tests/tickets_in.jsonl` (6 tickets) | `tests/tickets_golden.jsonl` | Verdicts PASS, BLOCK, BLOCK, WARN, WARN, BLOCK: clean Kalshi ticket; unprotected YES prop with Protected Picks off; Dabble with 15 legs; Dabble with 16; curve-priced ticket with a protected YES under 96c and a same-player stack; ticket with a capped leg and an unpriced leg |
| Dabble pools | `tests/dabble_pool_ok_in.jsonl` (24 legs), `tests/dabble_pool_short_in.jsonl` (12 legs) | `tests/dabble16_ok_golden.json` (16 legs from 22 eligible), `tests/dabble16_short_golden.json` (`NO_SLIP`, 11 picked) | One-per-player and two-per-game caps; the refusal branch |
| Scorecard | `tests/scorecard_small_in.jsonl` (22 rows, 20 scored, 2 slates); the 1,265 real Dec 26 rows | `tests/scorecard_small_golden.json`; `scorecard_2026-12-26.json` | Slate and game clustering, null checks under 100 legs |

`test_gap_ledger.py` holds 8 golden tests over 72 golden objects (62 leg rows, 6 tickets, 2 slips, 2 scorecards), a parity test on the 787 real Dec 27 legs when the CLA-265 pool file is present, and 15 worked-example tests. The fixture multiples are synthetic: two fixture tickets show a positive `ev_usd`, which no real ticket did.

I read the port line by line against the jq programs after it was written and found no divergence, but reading is not running. Points a reviewer should check first, because jq and Python differ on them: jq `round` is half away from zero; `//` treats null and false (not 0) as missing; `"" | split("-")` is an empty list; `null < 0.96` is true in jq, so the scorecard's protected under-96c block includes a protected leg with no ask; `group_by` orders groups by key with null first.

Behaviours the goldens make visible, all intended but worth knowing:

- A protected YES is priced from its ask band even when no bid is on file, because the evidence for that class (5.4) is ask-based. Unprotected legs with no bid are unpriced.
- An unprotected YES prop can carry tier `SECURE90` while its action is `SWAP_TO_PROT`. The tier describes the probability; the action says what the builder must do.
- The scorecard's protected under-96c block is defined by ask, so it includes legs priced from a twin mid.

Worked examples. The leg rows are Stage A outputs in `tests/legs_golden.jsonl`; the two ticket rows follow from the Stage B rules in 3.2.

| Input | Output |
|---|---|
| NO ceiling, ask 0.94, bid 0.91, model 0.9387 | `p_anchor` 0.925 (`mid`), `SECURE90`, `edge_at_anchor` −0.0189, `kalshi_action` `OK` |
| Unprotected YES player prop, ask 0.92, bid 0.90 | `p_anchor` 0.91, flag `YES_PROP_NEEDS_PROT`, `kalshi_action` `SWAP_TO_PROT` |
| Protected YES, ask 0.93, no twin mid | `p_anchor` 0.86 (`prot_band_haircut`), flag `PROT_UNDER_96`, tier `PRICED` |
| Protected YES, ask 0.87 / ask 0.80 | `p_anchor` 0.83 / 0.71 |
| Protected YES, ask 0.97 | `p_anchor` 0.96, `SECURE90` |
| Protected YES, ask 0.93, twin mid 0.86 | `p_anchor` 0.86 (`prot_twin_mid`), no haircut flag |
| NO ceiling, ask 0.95, bid 0.87 | `wide`, `p_anchor` 0.9204, flag `WIDE_QUOTE`, tier `PRICED` (a wide quote is never `SECURE90`) |
| Bid missing or under 30c, live | `UNPRICED`, `kalshi_action` `EXCLUDE` |
| Bid missing, `replay` true, ask 0.93 | `p_anchor` 0.92 (`replay_ask_less_1pp`) |
| NO ceiling with `expo_usd >= expo_cap_usd` | flag `AT_EXPOSURE_CAP`, `kalshi_action` `SWITCH_PLAYER` |
| NO ceiling, rung 25, last-20 maximum below 25 over 10+ games | `g4_zero_reach` 1, flag `G4_ZERO_REACH_SHADOW`, probability unchanged |
| Soccer row | flag `OUT_OF_SCOPE_SPORT`, both actions `EXCLUDE` |
| Row logged after tip | flag `IN_PLAY`, both actions `EXCLUDE` |
| Dabble leg, no-vig 0.83 / no no-vig price | `p_anchor` 0.83 / `UNPRICED`, `dabble_action` `EXCLUDE` |
| Dabble ticket with 15 legs | `BLOCK`, `DABBLE_NOT_16_LEGS` |
| Kalshi ticket, `protected_picks` not true | `BLOCK`, `PROTECTED_PICKS_NOT_ON` |

## 8. Promotion criteria

Written now, before any Dec 27 result. Each piece is promoted on its own. "Dates" means graded slates after Dec 26.

| ID | Piece | Promote when | Kill or rework when |
|---|---|---|---|
| P1 | `p_anchor` replaces the model probability in joint (parlay) math; `counts_as_90` defines the 90%+ tier | 6+ dates and 1,500+ `SECURE90` legs; hit − anchor within ±1.0 pp and within 2 clustered SEs; Brier(anchor) ≤ Brier(model) and ≤ Brier(ask) + 0.0005 pooled; 8-leg synthetic tickets (5.3 method, 60+ tickets) with wins within ±15% of the sum of mid products | `SECURE90` hit rate more than 2 pp under the anchor with z below −2, or Brier(anchor) above Brier(model) by more than 0.001 pooled |
| P2 | Protected YES haircut bands and the 96c rule | 4+ dates and 150+ placed protected YES legs under 96c with hit − anchor within ±3 pp; 60+ legs at 96c+ hitting 97%+ | Either band misses by more than 5 pp on 100+ legs: refit from all dates or fall back to the twin mid only |
| P3 | Stage B verdict shown in the pre-bet audit (advisory) | 60+ placed tickets over 5+ dates; mean `exp_miss` within ±0.5 of realized; sum of `p_le1_miss` within a factor of 2 of the realized count when the sum is 4 or more | Expected misses low by more than 1.0 per ticket |
| P4 | Stage C as the Dabble 16 picker | 10+ slips; mean hits within ±1.0 of `exp_hits`; zero slips with a leg count other than 16 (also a unit test) | Mean hits more than 1.5 under `exp_hits` |
| P5 | Zero-reach NO flag (G4) | 10+ further dates; flagged minus unflagged at 90c+ at least +1.5 pp with z ≥ 2 and positive on 70%+ of dates | Stays shadow otherwise |
| P6 | Wide-quote anchor | 300+ wide legs with hit − anchor within ±2 pp | Outside ±4 pp: keep wide quotes `UNPRICED` |

Hard `BLOCK` reasons that restate standing rules (six sports, Protected Picks, `*PROT`, 16 legs, exposure cap) need no statistical promotion; they need a decision by the owner of the pre-bet audit on whether the shadow feed may block.

The Dec 26 scorecard already shows one failing check (`anchor_brier_le_model`). P1 is judged on pooled dates for that reason: a single slate cannot rank sources whose scores differ by 0.0003.

## 9. Limitations

- **Python not run.** The port and its tests are unverified beyond a read-through.
- **Protected bid side unseen.** Today's tracker slot holds no protected-series quotes and the placed-ticket ledger has no bids, so the prototype prices a protected YES from its ask alone.
- **Three sports, tight quotes.** The mid rule is tested on NBA, NCAAB and NHL quotes 5c wide or tighter. For NFL, NCAAF and MLB the only evidence is placed legs at their asks.
- **Protected haircut is in-sample** apart from one day, on six dates of data.
- **Independence.** Stage B multiplies leg probabilities. Dispersion ran 1.1 to 1.4, and same-player legs are correlated at about 0.18 (CLA-175). The win probability of a stacked ticket is therefore approximate; expected misses are not affected by correlation.
- **One slate is one draw.** The 31 tickets of Dec 26 share legs; their at-most-two-miss count (1 against 5.2 expected) is a single correlated outcome.
- **TL has no bids,** so the ticket replay uses ask − 1 pp rather than the mid that live use would have.
- **Quote time.** The tracker panel uses the last quote before tip. CLA-208 found the mid under-confident on very wide early quotes; Stage A marks those `wide` and never `SECURE90`.
- **Post hoc choices** made in this session, before seeing their effect: shrinkage of 100 (tickets) and 200 (leg shift), the 0.03 `MODEL_ABOVE_MARKET` tolerance, the 1.25 overstatement warning, the two-per-game Dabble cap. The protected haircut bands were chosen after seeing the band table.
- **Stage C refuses most historical slates** (30 of 39) because it needs a no-vig price on 16 legs.

## 10. Files

All under `research/claude_architect/reports/CLA-274_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `README.md` | | Commands, analysis programs, check values |
| `stage_a_leg_anchor.jq`, `stage_b_ticket_audit.jq`, `stage_c_dabble16.jq`, `stage_d_scorecard.jq` | | Stage programs as executed |
| `gap_ledger.py`, `test_gap_ledger.py` | | Python port and tests, not executed |
| `tests/` | | Fixtures and jq goldens (section 7); `all_stage_a.jsonl` is a 62-row intermediate |
| `panel_trk26.jsonl` | 26,977 | Unified tracked-leg panel, Dec 3–26 |
| `wf_tickets.jsonl` | 413 | Per-ticket walk-forward survival scores (V0, V1, V2) |
| `replay_legs_dec.jsonl` | 11,415 | Stage A rows for December placed ticket-legs (replay mode) |
| `replay_tickets_dec.jsonl` | 299 | Stage B rows for December placed tickets (250 fully priced) |
| `shadow_gap_legs_2026-12-26_graded.jsonl` | 1,265 | Stage A rows for Dec 26 with results |
| `scorecard_2026-12-26.json` | 1 | Stage D output for Dec 26 |
| `shadow_gap_legs_2026-12-27.jsonl` | 787 | Stage A rows for today's 8:00 AM slot (forward test input) |
| `dabble_gap_legs_graded.jsonl` | 962 | Stage A rows for graded Dabble legs |
| `dabble16_replay.jsonl` | 39 | Stage C output per Dabble slate |

Sources cited: `research/discovery/2026-12-24_discovery.md`; reports CLA-103, CLA-111, CLA-171, CLA-173, CLA-175, CLA-181, CLA-184, CLA-205, CLA-208, CLA-210, CLA-213, CLA-261, CLA-265 in `research/claude_architect/reports/`.
