# CLA-306 — Follow-through on CLA-261: what can go into a Kalshi combo right now (prototype v2)

Worker 7, Claude Architect. Written 2026-12-27, 14:32–15:10 PT. Reference input: `cla-261_implementation_prototype_1_what_can_go_into_a_kalshi_combo_r.md` and its folder `CLA-261_scripts/`.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research prototype. No database was opened, no production file was edited, no order or RFQ was sent, nothing was committed. Results for games dated Dec 27 or later were not opened (holdout lock); every outcome used below is from games through Dec 26.

## 1. Summary

CLA-261 built a three-stage lint (series registry, leg lint, ticket lint) and left seven things open. This brief closes five of them, builds the two pieces CLA-261 only described in words (the exposure-cap rule and the 16-leg Dabble list), and tests the 90% tier on a panel CLA-261 did not have.

| CLA-261 left open | What this brief did | Result |
|---|---|---|
| The 90% tier was tested only on placed legs, without bids | Ran the v2 lint on 16,945 graded, unselected candidate legs, each priced with one quote 30 minutes before the slate's first tip (bid and ask), Dec 3–26 | Secure legs: 3,146, hit 93.9% against 93.2% predicted (game-clustered SE 0.5). Usable legs outside the tier: 685, hit 89.1% |
| "CLA-184 says the smaller of model and mid holds; CLA-261 says it loses" | Scored both rules on both definitions of a "90% leg" | Both reports are right about their own set. The mid is at least as good on each set, so the lint keeps the price and lets the model neither promote nor demote |
| Today's shadow file had no protected, total or spread legs | Linted 733 pool legs (535 protected floors with their own bid and ask, plus totals and spreads) using each leg's last quote before its own tip | 191 secure legs. Of 535 protected floors, 53 are asked at 96c or more and 48 pass the full test |
| Tier test depended on floating-point detail | v2 compares the four-decimal rounded anchor | No row changes on 19,340 real legs (331 sit exactly at 0.90). The fix removes a dependence, not an error |
| Game-event series could carry the tier flag with no evidence | v2 withholds `secure90` from those classes and warns | — |
| "Switch players, never a tighter rung" was prose | New stage D: ladder ranks, cap states, pick lists | Replay: switching players hit 96.0% (126 legs); the tighter rung of the capped player hit 87.7% (114 legs) |
| The Dabble list was a one-line sketch | Stage D emits exactly 16 legs or nothing (`DABBLE_NOT_16`) | 13 of 19 slates could fill 16 legs; legs hit 95.6% in both settings tested |
| Python port never executed | Python is still refused in this runner. v2 was checked in jq against v1 instead; a v2 port with 43 tests is in section 9 | v2 matches v1 on all 42 shared fields of 1,295 rows. Port still unexecuted |
| Dec 27 forward test | **Not graded.** Results from Dec 27 onward are closed to research workers | New frozen predictions are in section 8 |

What the new runs show:

1. **The secure tier is calibrated on unselected candidates.** 3,146 legs in 221 games: hit 93.87%, mean `p_leg` 93.18%, gap +0.68 points (SE 0.47). It held in all four chronological folds (92.6%, 93.4%, 94.9%, and 94.7% on Dec 26). The Brier score of `p_leg` ties the ask (0.0576 against 0.0575): the tier adds no sharpness, it sorts legs by a price that is honest.
2. **Empty and wide books are where the price is wrong.** Legs asked at 90c+ with a bid under 30c hit 34 of 84 (40.5%); the lint already blocks them. Usable legs at 90c+ with a quote wider than 5c hit 85.4% against an ask of 95.3% (82 legs; gap to `p_leg` −6.9 points, SE 4.6). The tier keeps excluding both.
3. **Model probability: neither promote nor demote.** Legs the model rates 90%+ while the mid is below 90c hit 84.0% (1,473 legs; model said 92.6%, mid said 84.7%). Legs priced 90c+ that the model rates below 90% hit 93.2% (1,362 legs; mid 92.9%, model 83.2%).
4. **Protected floors: still a 90% leg only at 96c+.** Re-derived from the CLA-215 extract: 35 of 35 at 96c+, 181 of 207 (87.4%) at 90–96c, with the shortfall on each of the four dates. On today's pre-game quotes the protected mid sits 0.2c above the standard twin's mid (193 legs), which confirms on a new slate that the "premium" in a protected ask is half of a wider book.
5. **Capped rung: switch players.** With the eight safest picks of each slate treated as capped, the next-tighter rung of the same player hit 87.7% at a mean price of 85c; the next-safest leg of a different player hit 96.0% at 96c. Both are fairly priced; the tighter rung is simply a 10-point weaker leg.
6. **16 legs is a hard target even with the safest legs on the board.** Sixteen legs at 96.4% each is a 56% slip; realized legs hit 95.6% and 1 of 8 fully graded slips was clean (7 of 8 had at most one miss).
7. **Multiplier per unit of risk.** On today's quotes a secure protected floor keeps about 59% of its fair log-multiple after the half-spread; spread NO and total NO legs keep about 85% and 83%.

Recommendation: replace the CLA-261 shadow stages with the v2 stages as shadow output. Nothing here is proposed for live use; no cell clears the forward t ≥ 3.0 bar, and none was meant to: these are compliance and calibration checks. Two decisions for Blaine are in section 11.

## 2. Data and what ran

| Source | Rows | Used for |
|---|---:|---|
| `CLA-298_scripts/asof_legs_l30.jsonl` | 18,607 legs (17,312 dated Dec 3–26, of which 16,945 graded with an ask below 1.00; 1,295 dated Dec 27, ungraded) | tier replay at one build time, pick lists, cap replay |
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked legs with ask, mid, model probability, result, Dec 3–25 | anchor reconciliation |
| `CLA-215_scripts/prot_asof.jsonl` | 817 protected YES legs at placement | protected bands, re-derived |
| `CLA-295_scripts/in_pool_dec27.jsonl` | 733 legs: last quote before each leg's own tip from 26 pool snapshots | today's shadow rows (quotes only) |
| `CLA-298_scripts/ft_slim.jsonl`, tickers dated `26DEC27` | standard YES quotes before tip | twin quote in force at the protected quote's time |
| `CLA-261_scripts/tickets_in.jsonl`, `replay_placed.jsonl` | 85 tickets, 3,945 ticket legs, slates Dec 21–26 | ticket lint v2 |
| `CLA-261_scripts/registry_20261226.jsonl` | 167 series | stage A (unchanged) |

Everything ran as single-line `jq` programs between 14:35 and 15:00 PT. `python3` is refused in this runner, so the Python port is again unexecuted (section 9).

Leakage controls:

- The as-of panel prices every leg with its last quote at or before one build time per slate (first non-NCAAB tip minus 30 minutes). Outcomes are joined afterwards.
- The lint has no fitted parameter. Its thresholds (96c, 3c, 5c, 30c, 90%) were fixed by CLA-125, CLA-210, CLA-213, CLA-215 and CLA-261 on data through Dec 26. The as-of panel is a different set of legs (unselected candidates, not placed legs) but covers the same dates, so it is a robustness check, not a forward test. The Dec 26 fold is the newest graded data anywhere in this report.
- The 1,295 Dec 27 rows in the as-of panel carry no outcome; I checked that no row dated Dec 27 or later has one before using the file.
- Standard errors are clustered by game.

## 3. Prototype v2

Four stages. Stage A is CLA-261's, unchanged.

| Stage | Input | Output | New in v2 |
|---|---|---|---|
| A. Registry | series table | one row per series | — |
| B. Leg lint | registry + legs | `cla306.combo_elig.leg.v2` | rounded tier test, class guard, ladder key, route check, twin staleness, half-spread cost |
| D. Pick lists and caps | leg rows + config | `cla306.combo_elig.picklist.v1`, `cla306.combo_elig.cap.v1` | new stage |
| C. Ticket lint | leg rows + ticket header | `cla306.combo_elig.ticket.v2` | expected misses, registry age, return per dollar if clean |

### 3.1 Stage B v2: what changed

Every v1 field and reason code keeps its meaning. Changes:

| Change | Definition | Why |
|---|---|---|
| Rounded tier test | `secure90_px` is `round4(p_anchor) ≥ 0.90` (and ask ≥ 0.96 for a protected YES) | removes the dependence on double arithmetic that CLA-261 flagged in its limits. On 19,340 real rows the rounded and unrounded tests agree on every row, so this changes no result |
| Class guard | `tier_class_ok` is true for classes A to I. Game-event classes (`J_OTHER_YES`, `K_OTHER_NO`) get WARN `class_unvalidated_for_tier` and can never be `secure90` | no graded leg of those classes exists at 90c+ |
| Twin staleness | A protected YES takes the twin mid only if the twin quote is 5c or tighter **and** `twin_age_min` is missing or at most 180 | today's twin quotes were a median 97 minutes older than the protected quote, up to 464 |
| Ladder fields | `threshold_tk`: the numeric last part of a prop ticker (null for double-double style tickers). `ladder_key`: `game|subject|fam|side`; a protected series and its standard twin share one key | needed by the cap rule |
| Route check | Optional inputs `route_ask`, `route_bid` (the protected twin's quote, if the caller has it). `route_status` is `route_quoted` or `route_not_quoted`. `route_secure_px` is true when the route is quoted at 0.96 to below 1.00, the standard leg's own book is tight and its mid is 0.90+ | CLA-261 could name the twin ticker but not say whether it qualifies |
| Cost of the spread | `fair_mult` = 1 / `p_leg`; `half_spread_cost` = ln(ask / `p_leg`) | lets the builder compare legs by multiple kept per unit of risk |
| Registry stamp | `registry_snapshot` on every row | stage C warns when the snapshot is older than the slate date |

Anchor rule, unchanged except for the staleness test:

```
if ask is null:                               p_anchor = null
elif protected YES and twin usable:           p_anchor = twin mid          (twin_mid)
elif own book tight (bid >= 0.30, width<=5c): p_anchor = own mid           (own_mid)
elif no bid and not protected YES:            p_anchor = ask - 0.01        (ask_minus_1c)
else:                                         p_anchor = ask - 0.03        (ask_minus_3c)
p_leg = round4(p_anchor)

secure90_px = p_leg >= 0.90 and (class != A_PROT_YES or ask >= 0.96)
secure90    = secure90_px and tier_class_ok and not BLOCK
              and own quote tight and quote time before tip
```

The model probability (`cal_p`) is carried and never used (section 5.3).

### 3.2 Stage D: ladder ranks, exposure caps, pick lists

Input: leg v2 rows for one or more slates (field `d`) and one optional config row:

```json
{"cfg": true, "capped": ["<ticker>|<side>", "..."], "kalshi_n": 8, "kalshi_max_per_game": 1, "dabble_max_per_game": 2, "p_max": 1.0}
```

Definitions:

- `rung_rank`: position of the leg's threshold among the distinct thresholds quoted on its `ladder_key`, 1 = safest. For a NO ceiling the highest threshold is safest; for a YES floor the lowest.
- `cap_state` for each leg, given the `capped` list:
  - `rung_at_exposure_cap`: the leg itself is capped.
  - `same_rung_as_capped`: same ladder, same threshold (the protected or standard twin of a capped rung: the same proposition).
  - `tighter_rung_than_capped`: same ladder, and tighter than a capped rung (NO with a lower threshold, YES with a higher one).
  - otherwise null. A rung safer than the capped one stays available.
- `subject_capped`: the leg is a prop on the same game and player as any capped prop.
- A leg with a non-null `cap_state` or with `subject_capped` is never offered. The action is always `switch_player`. This is the standing rule: if the safer rung is at its cap, take a different player, never a tighter rung of the same one.

Pick lists (one row per slate and list):

| List | Candidates | Order | Constraints | Size |
|---|---|---|---|---|
| `kalshi_secure` | `secure90`, not capped, `p_leg ≤ p_max` | `p_leg` descending, then ticker | one leg per player (per series for non-props), at most `kalshi_max_per_game` per game | up to `kalshi_n`; status `SHORT` if fewer |
| `dabble16` | `dabble_ok`, not capped, `p_leg ≤ p_max` | same | one per player, at most `dabble_max_per_game` per game | exactly 16; otherwise status `DABBLE_NOT_16` and no legs |

`p_max` lets the caller stay inside the price band a board actually offers (Dabble does not list 98% lines) or trade a little hit rate for multiple.

### 3.3 Stage C v2: ticket lint

All v1 fields, plus:

| Field | Definition |
|---|---|
| `n_secure90` | legs in the full tier (v1 had only the price-only count) |
| `exp_miss`, `exp_miss_graded` | Σ (1 − `p_leg`) over all priced legs, and over graded legs only |
| `half_spread_cost_sum`, `ask_over_fair` | Σ ln(ask / `p_leg`); exp(−Σ), the share of the fair multiple that the product of asks would pay |
| `ret_per_dollar_clean` | fill multiple (or posted multiple) × `p_all_hit`: dollars back per $1 staked if every leg must hit, legs independent |
| `registry_snapshot`, `registry_stale` | oldest snapshot stamp among the legs; stale when its date is before the slate date |
| New ticket warnings | `registry_stale`, `class_unvalidated_leg`, `exp_miss_ge_2` |

`exp_miss_ge_2` follows CLA-299 (379 real tickets with two or more expected misses returned nothing). It is a warning, not a block: Protected Picks pay-out terms are not on disk, so the lint reports both `p_all_hit` and `p_at_most_one_miss`.

## 4. Shadow-output schema

### 4.1 Leg row `cla306.combo_elig.leg.v2`

All `cla261.combo_elig.leg.v1` fields (CLA-261 section 6.1) with `v: 2`, plus:

| Field | Type | Notes |
|---|---|---|
| `registry_snapshot` | string or null | snapshot time of the registry row used |
| `threshold_tk`, `ladder_key` | number or null, string or null | props with a numeric rung only |
| `route_ask`, `route_bid`, `route_status`, `route_secure_px` | number or null ×2, string or null, bool | see 3.1 |
| `twin_age_min` | number or null | minutes between the twin quote and the leg quote |
| `tier_class_ok` | bool | false for game-event classes |
| `fair_mult`, `half_spread_cost` | number or null | 1 / `p_leg`; ln(ask / `p_leg`) |
| pass-through | | adds `tb` (build time) to the v1 list |

Real row from the replay (quote 14:13 PT on Dec 3, slate build time 15:30 PT):

```json
{"v":2,"schema":"cla306.combo_elig.leg.v2","ticker":"KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25","side":"no","series":"KXNBAPTS","sport":"nba","fam":"PTS","kind":"prop","elig_class":"C_NO_CEIL","is_prot":false,"in_snapshot":true,"registry_snapshot":"2026-12-26T17:00:00-08:00","game":"26DEC03UTAPOR","subject":"PORJHOLIDAY5","threshold_tk":25,"ladder_key":"26DEC03UTAPOR|PORJHOLIDAY5|PTS|no","struct_status":"PASS","block_reasons":[],"warn_reasons":[],"kalshi_combo_ok":true,"kalshi_action":"use","route_ticker":null,"route_status":null,"route_secure_px":false,"ask":0.95,"bid":0.92,"width":0.03,"quote_status":"tight","p_anchor":0.935,"p_anchor_source":"own_mid","p_leg":0.935,"secure90":true,"secure90_px":true,"tier_class_ok":true,"booster_band":true,"mult_naive":1.0526,"fair_mult":1.0695,"half_spread_cost":0.0159,"dabble_ok":true,"outcome":1}
```

### 4.2 Pick-list row `cla306.combo_elig.picklist.v1`

| Field | Type | Notes |
|---|---|---|
| `slate`, `list` | string | `list` is `kalshi_secure` or `dabble16` |
| `n_requested`, `n_candidates`, `n` | int | `n` is 0 when the Dabble list cannot reach 16 |
| `status` | `OK` / `SHORT` / `DABBLE_NOT_16` | |
| `n_games`, `min_p_leg`, `p_all_hit`, `exp_miss` | | independence assumed |
| `legs` | array | `ticker`, `side`, `p_leg`, `ask`, `game`, `subject`, `elig_class`, `rung_rank`, `outcome` |
| `n_graded`, `n_hit` | int | filled by the post-mortem join |

### 4.3 Cap row `cla306.combo_elig.cap.v1`

One row per leg that a cap removes: `slate`, `ticker`, `side`, `ladder_key`, `threshold_tk`, `rung_rank`, `cap_state`, `subject_capped`, `cap_action` (always `switch_player`), and `p_leg`, `ask`, `struct_status`, `quote_status`, `secure90`, `outcome` for audit.

### 4.4 Ticket row `cla306.combo_elig.ticket.v2`

CLA-261 section 6.2 fields with `v: 2`, plus the fields in 3.3.

### 4.5 How each consumer reads the rows

| Consumer | Reads | Rule |
|---|---|---|
| Parlay builder | `kalshi_secure` pick list; leg fields `kalshi_action`, `route_ticker`, `route_secure_px`, `secure90`, `booster_band`, `p_leg`, `half_spread_cost` | Anchor with legs from the pick list. Pass the rungs already at their exposure cap in `capped`; the list then moves to other players by construction. A routed YES prop is usable only through its protected twin, and counts as secure only when `route_secure_px` is true or the twin has been linted itself. Add boosters from `booster_band` legs, preferring the lowest `half_spread_cost` |
| Dabble 16-leg builder | `dabble16` pick list | Use it only with status `OK`. Feed stage D only rows whose proposition exists on the Dabble board (the stage does not know the board), and set `p_max` to the highest price the board's lines correspond to. Kalshi `15+` is over 14.5 |
| Pre-bet audit | ticket row `ticket_status`, `ticket_block_reasons`, `ticket_warn_reasons`, `exp_miss`, `p_all_hit`, `p_at_most_one_miss`, `registry_stale` | Shadow first. Later: refuse `BLOCK`; show `exp_miss_ge_2` and `registry_stale` to the operator |
| Post-mortem | `outcome` on leg rows; `n_graded`, `n_hit` on pick lists; cap rows | Hit rate, mean `p_leg` and Brier score by `secure90`, `p_anchor_source`, `elig_class`, `quote_status`; for cap rows, compare `tighter_rung_than_capped` legs with the picks that replaced them |

## 5. Backtests

"Gap" is hit rate minus mean predicted probability; negative means the prediction was too high. Standard errors are clustered by game. No parameter was fitted anywhere in this section, so the chronological folds are a stability check.

### 5.1 The 90% tier on unselected candidates, one build time per slate

16,945 graded legs (NBA and NHL props), 19 slates, Dec 3–26. Lint actions: `use` 11,582, `route_to_prot_twin` 5,194, `drop` 125, `switch_leg` 44.

Legs at ask 0.90 to below 1.00: 5,123 in 222 games.

| Set | n | Games | Hit | Mean ask | Mean `p_leg` | Gap to `p_leg` (SE) | Brier, `p_leg` | Brier, ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All at ask 0.90+ | 5,123 | 222 | 0.9170 | 0.9338 | 0.9233 | −0.0063 (0.0047) | 0.0759 | 0.0765 |
| `secure90` (NO ceilings, tight book, mid 0.90+) | 3,146 | 221 | 0.9387 | 0.9418 | 0.9318 | +0.0068 (0.0047) | 0.0576 | 0.0575 |
| Usable, not secure | 685 | 192 | 0.8905 | 0.9079 | 0.8949 | −0.0044 (0.0119) | 0.0980 | 0.0986 |
| — of which tight book, mid below 0.90 | 603 | 191 | 0.8955 | 0.9018 | 0.8912 | +0.0044 (0.0126) | 0.0936 | 0.0937 |
| — of which wide book | 82 | 48 | 0.8537 | 0.9526 | 0.9226 | −0.0689 (0.0462) | 0.1301 | 0.1352 |
| Standard YES props (routed) | 1,208 | 117 | 0.9114 | 0.9259 | 0.9166 | −0.0052 (0.0095) | 0.0803 | 0.0805 |
| — routed, tight book, mid 0.90+ | 911 | 117 | 0.9199 | 0.9332 | 0.9244 | −0.0045 (0.0095) | 0.0734 | 0.0735 |

The remaining 84 legs at 90c+ are drops: every one has an empty book (bid under 30c). They hit 34 of 84 (section 5.2).

By chronological fold:

| Fold | Secure: n, games, hit, `p_leg`, gap (SE) | Usable, not secure: n, hit, `p_leg` | Routed YES, mid 0.90+: n, hit, `p_leg` |
|---|---|---|---|
| Dec 3–9 | 719, 69, 92.6%, 92.9%, −0.2 (1.0) | 152, 88.8%, 89.3% | 133, 93.2%, 92.4% |
| Dec 10–16 | 1,075, 73, 93.4%, 93.3%, +0.2 (0.8) | 278, 90.7%, 89.6% | 300, 91.7%, 92.3% |
| Dec 17–25 | 1,107, 60, 94.9%, 93.4%, +1.6 (0.8) | 208, 85.6%, 89.6% | 409, 91.9%, 92.5% |
| Dec 26 | 245, 19, 94.7%, 93.1%, +1.6 (1.7) | 47, 95.7%, 89.1% | 69, 91.3%, 92.5% |

Secure tier by sport and by price band:

| Cut | n | Games | Hit | `p_leg` | Gap (SE) | Brier |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 2,611 | 117 | 0.9406 | 0.9338 | +0.0068 (0.0050) | 0.0558 |
| NHL | 535 | 104 | 0.9290 | 0.9220 | +0.0069 (0.0127) | 0.0661 |
| `p_leg` 0.90–0.93 | 1,525 | 219 | 0.9292 | 0.9132 | +0.0160 (0.0063) | 0.0661 |
| `p_leg` 0.93–0.96 | 1,129 | 189 | 0.9415 | 0.9417 | −0.0001 (0.0074) | 0.0550 |
| `p_leg` 0.96+ | 492 | 125 | 0.9614 | 0.9668 | −0.0054 (0.0084) | 0.0371 |

Reading:

- The tier's hit rate matches its predicted probability within one and a half standard errors overall, in both sports and in every fold. This is the test CLA-261 could not run: full quotes, unselected legs, one decision time.
- The 4.8-point difference between secure legs (93.9%) and usable legs outside the tier (89.1%) is the price doing its job, not an edge: both groups hit what their mid says.
- The lowest band runs +1.6 points over its mid (z 2.5). With about 25 looks in this brief (section 10) a z of 2.5 is what chance produces, and CLA-103 found the mid calibrated in this band. It is listed as a look, not a lead.
- Routed standard YES props with a mid of 0.90+ hit 92.0% against a mid of 92.4%. The standard contract is honestly priced; what blocks it is the Protected Picks rule, and what decides whether its protected twin is a 90% leg is the twin's own ask (section 5.4).
- The whole booster band (ask 80–98c, tight, not blocked): 7,779 legs, hit 88.34% against `p_leg` 88.01% (gap +0.33, SE 0.44; Brier 0.1004 for both `p_leg` and ask).

Rounding fix: across the 18,607 as-of rows and the 733 pool rows, 331 legs have an anchor of exactly 0.90. The rounded test and the unrounded test agree on all of them, so v1 and v2 put the same legs in the tier. (My first count of "99 affected legs" was wrong: it picked up wide and empty books anchored at ask minus 3c. The corrected count is zero.)

### 5.2 Why wide and empty books stay out

Empty books (bid under 30c, the `empty_book` block). 125 graded legs had one at build time, with a mean ask of 91.5c. They hit 42 of 125 (33.6%). The 84 of them asked at 90c or more hit 34 of 84 (40.5%). An ask with no real bid behind it is a stale placeholder, not a price. This is the largest effect in the report and it is already a hard block in the lint; CLA-213 set the 30c line.

Wide books (width over 5c, bid 30c or more). 82 usable legs at ask 90c+ hit 85.4% against a mean ask of 95.3%; even the 3c haircut (`p_leg` 92.3%) overstates them by 6.9 points (SE 4.6, 48 games). The sample is small and the interval reaches zero, so this supports the existing exclusion from the tier and is not a new haircut.

### 5.3 Price or model: reconciling CLA-184 and CLA-261

`panel_trk.jsonl`, 25,712 tracked legs, Dec 3–25. Two different sets are both called "90% legs":

- **P**: priced 90c+ (ask ≥ 0.90). CLA-261 scored this set.
- **M**: rated 90%+ by the model (`cal_p` ≥ 0.90). CLA-184 scored this set.

| Sport, set | n | Hit | Mid | Model | Smaller of the two | Brier: mid | Brier: model | Brier: smaller |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NCAAB, P | 5,420 | 0.9371 | 0.9362 | 0.9123 | 0.9011 | 0.0580 | 0.0623 | 0.0620 |
| NCAAB, M | 4,638 | 0.9157 | 0.9190 | 0.9459 | 0.9109 | 0.0721 | 0.0774 | 0.0724 |
| NBA, P | 3,631 | 0.9254 | 0.9249 | 0.9294 | 0.9242 | 0.0687 | 0.0687 | 0.0687 |
| NBA, M | 3,145 | 0.9310 | 0.9299 | 0.9349 | 0.9294 | 0.0640 | 0.0640 | 0.0640 |
| NHL, P | 516 | 0.9205 | 0.9149 | 0.9254 | 0.9147 | 0.0734 | 0.0734 | 0.0734 |
| NHL, M | 542 | 0.9114 | 0.9125 | 0.9248 | 0.9124 | 0.0804 | 0.0807 | 0.0804 |

The two cells where model and price disagree about the 90% line (all three sports pooled):

| Cell | n | Hit | Mid | Model |
|---|---:|---:|---:|---:|
| Model 0.90+, mid below 0.90 (the model would promote) | 1,473 | 84.0% | 84.7% | 92.6% |
| Mid 0.90+, model below 0.90 (the model would demote) | 1,362 | 93.2% | 92.9% | 83.2% |

Reading:

- On set M the smaller-of-two rule beats the raw model by a wide margin (NCAAB Brier 0.0724 against 0.0774). That is CLA-184's result and it stands.
- On set P the smaller-of-two rule loses to the mid (NCAAB 0.0620 against 0.0580). That is CLA-261's result and it stands.
- The rule has two halves. Where the model is above the price it returns the price, which is right (84.0% realized against 92.6% claimed). Where the model is below the price it returns the model, which is wrong (93.2% realized against 83.2% claimed). The mid alone gets both halves right and is at least as good on both sets (0.0721 against 0.0724 on M).
- In NBA and NHL the stored model probability is so close to the price that the choice does not matter.

So the lint's rule is stated precisely as: the leg probability is the price anchor; a model probability can neither lift a leg into the 90% tier nor remove one from it. Any gate that currently applies the smaller-of-two rule to qualify 90% floors is safe on the promote side and too strict on the demote side. This is a calibration statement about tracked candidates through Dec 25; it says nothing about edge.

### 5.4 Protected floors

Re-derived from `CLA-215_scripts/prot_asof.jsonl`: 506 graded NBA protected YES legs placed before tip with an ask below 1.00, four dates (Dec 21, 23, 25, 26). The band counts reproduce CLA-261 exactly.

| Ask band | n | Hits | Hit rate |
|---|---:|---:|---:|
| below 0.80 | 30 | 19 | 63.3% |
| 0.80–0.90 | 234 | 191 | 81.6% |
| 0.90–0.94 | 144 | 125 | 86.8% |
| 0.94–0.96 | 63 | 56 | 88.9% |
| 0.96+ | 35 | 35 | 100% |

The 0.90–0.96 band by date, which CLA-261 did not show:

| Date | n | Hits | Hit rate | Mean ask |
|---|---:|---:|---:|---:|
| Dec 21 | 89 | 77 | 86.5% | 0.924 |
| Dec 23 | 47 | 43 | 91.5% | 0.920 |
| Dec 25 | 17 | 14 | 82.4% | 0.924 |
| Dec 26 | 54 | 47 | 87.0% | 0.924 |
| All | 207 | 181 | 87.4% | 0.923 |

The 96c+ band was 7 of 7, 15 of 15, 3 of 3 and 10 of 10 on the same dates. The shortfall under 96c is present on all four dates, between 0.5 and 10 points. Siblings measured the same thing on larger placed-leg extracts (CLA-296: 530 of 644 under 96c; CLA-299: 492 legs at 85–95c hit 84.6% against 90.1c) and CLA-295 put the NBA figure at z −2.8 with game clustering. It does not clear t 3.0 and it is NBA only, so the 96c rule stays a shadow tier rule.

A structural check that needs no outcomes, on today's pre-game quotes (section 7): for the 193 NBA protected legs with a tight standard-twin quote no more than 180 minutes older, the protected mid is 0.2c above the twin mid. For the 23 with a twin quote within 30 minutes: protected mid minus twin mid +0.13c, protected ask minus twin mid 1.98c, protected book 3.7c wide against 2.7c. This repeats CLA-215's finding on a new slate: a protected ask is the same fair price plus half of a wider book. It also means `own_mid` and `twin_mid` are interchangeable anchors when the protected book is tight, which is what the lint assumes.

### 5.5 Pick lists: eight secure Kalshi legs, sixteen Dabble legs

Stage D on the as-of panel, 19 graded slates, two settings. Every pick uses only the quote at build time. "Fully graded" means every leg of the list has an outcome.

| List, setting | Slates with a full list | Graded legs | Hits | Hit rate | Mean `p_leg` | Fully graded lists | Clean | Expected clean | At most one miss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `kalshi_secure`, 8 legs, one per game, no price cap | 12 of 19 | 128 | 122 | 95.3% | 96.5% | 17 | 12 | 13.4 | 17 |
| `kalshi_secure`, `p_max` 0.95 | 12 of 19 | 127 | 121 | 95.3% | 94.6% | 16 | 11 | 11.0 | 16 |
| `dabble16`, 2 per game, no price cap | 13 of 19 | 203 | 194 | 95.6% | 96.4% | 8 | 1 | 4.2 | 7 |
| `dabble16`, `p_max` 0.95 | 13 of 19 | 204 | 195 | 95.6% | 94.6% | 9 | 5 | 3.6 | 8 |

Reading:

- Seven slates had fewer than eight games with a secure leg, so the Kalshi list came back `SHORT` (2 to 7 legs). Six slates could not supply 16 legs at two per game; the Dabble list returned `DABBLE_NOT_16` and no legs, as the standing rule requires.
- The very top of the price ladder did not buy extra hit rate on this sample: picks at a mid of 96–98.5% and picks capped at 95% both hit 95.3–95.6%. The first group is 0.8–1.2 points under its price, the second 0.7–1.0 points over. Each difference is inside sampling noise for 130 to 200 legs (one standard error is 1.5 to 2 points). It does mean that capping at 0.95 costs nothing visible here while paying a larger multiple.
- Dabble: sixteen legs at 96.4% each is a 56% slip on paper. Realized: 9 misses in 203 legs against 7.4 expected, 1 clean slip of 8 against 4.2 expected, 7 of 8 with at most one miss. With the cap at 0.95: 5 clean of 9 against 3.6 expected. Pooled over both settings, 6 clean of 17 against 7.8 expected. The same slates appear in both rows, so this is not 17 independent slips.
- These are Kalshi propositions priced by Kalshi. A Dabble slip only inherits these numbers where its line equals the Kalshi rung.

### 5.6 The exposure-cap rule: switch players or take the tighter rung

Replay: on each of the 19 slates the eight `kalshi_secure` picks (130 legs, every one the safest rung of its ladder) were declared capped, and stage D was run again with that `capped` list.

| Option | Legs | Graded | Hits | Hit rate | Mean `p_leg` | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| The capped legs themselves | 130 | 128 | 122 | 95.3% | 0.965 | 0.975 |
| Stage D's answer: next-safest secure leg of a different player | 129 | 126 | 121 | 96.0% | 0.958 | 0.968 |
| Forbidden move: next-tighter rung of the same player | 116 | 114 | 100 | 87.7% | 0.851 | 0.860 |
| — of which usable (not blocked, tight book) | 112 | 110 | 97 | 88.2% | 0.849 | 0.858 |
| — of which still in the secure tier | 22 | 22 | 21 | 95.5% | 0.916 | 0.925 |

Stage D removed 134 tighter rungs and 738 other legs of the capped players from the candidate set. 14 capped ladders had no tighter rung quoted; 17 tighter rungs were priced under 80c.

Reading: switching players kept the hit rate (96.0% against 95.3% for the capped legs). Dropping one rung on the same player gave up 8.3 points of realized hit rate and 10.7 points of price. Both options are fairly priced, so this is not a mispricing: the tighter rung is a different, weaker leg, and only 22 of 116 were still 90% legs. For an eight-leg ticket the difference is a 71% ticket against a 27% ticket (0.958⁸ against 0.851⁸). The standing rule is right on hit probability. CLA-262 found the same direction on real tickets (swap beat the tighter rung by 13 points).

### 5.7 Ticket lint v2 on placed tickets, Dec 21–26

85 tickets, 3,945 ticket legs, 3,758 graded. Outcomes come from CLA-261's extract, cut before any Dec 27 game.

| Slate | Tickets | Graded legs | Missed | Expected misses at `p_leg` | Tickets with 2+ expected misses |
|---|---:|---:|---:|---:|---:|
| Dec 21 | 27 | 1,458 | 222 | 197.4 | 27 |
| Dec 22 | 4 | 242 | 32 | 26.4 | 4 |
| Dec 23 | 8 | 317 | 71 | 53.6 | 8 |
| Dec 25 | 10 | 322 | 31 | 46.3 | 10 |
| Dec 26 | 36 | 1,419 | 191 | 179.1 | 34 |
| All | 85 | 3,758 | 547 | 502.8 | 83 |

- Realized misses ran 8.8% above the number the anchors predict (547 against 502.8), four slates over and one under. The 547 equals CLA-261's count (56 on blocked legs plus 491). Ticket legs repeat across tickets, so no standard error is attached; CLA-295 measured the same excess on 353 graded tickets against asks (+0.60 legs per ticket, z 2.8).
- 83 of 85 tickets carried two or more expected misses. Of those, 6 finished with at most one miss among their graded legs (3 of them on Dec 25, where a quarter of the legs are ungraded). The lint's `exp_miss_ge_2` warning fires on nearly everything placed that week.
- 882 of the 3,945 ticket legs (22%) were in the price-only 90% tier.
- Ticket status: 77 BLOCK, 8 WARN, 0 PASS. As CLA-261 noted, most blocks come from Protected Picks not being logged before Dec 25 and from unprotected YES props.

### 5.8 Multiple kept per leg, by class (today's pre-game quotes, no outcomes)

From the 191 secure legs in today's pool file. `half_spread_cost` is ln(ask / `p_leg`); "kept" is ln(1/ask) divided by ln(1/`p_leg`), computed from class means, so treat it as approximate.

| Class | Secure legs | Mean 1/ask | Mean half-spread cost | Share of fair log-multiple kept |
|---|---:|---:|---:|---:|
| Protected YES floor (ask 96c+) | 48 | 1.031 | 0.0208 | about 59% |
| Team total / total YES | 36 | 1.029 | 0.0093 | about 75% |
| Total NO (tail ceiling) | 40 | 1.045 | 0.0089 | about 83% |
| Spread NO (tail) | 66 | 1.042 | 0.0073 | about 85% |

Across all 733 pool legs the cost is 2.2% per protected floor (NBA 2.1%, NFL 2.4%), 1.4–1.5% per total leg and 0.8% per spread NO; NHL total legs cost 2.4–2.6% because their books are wide. CLA-295 measured the same ordering (1.8–2.1% for protected floors, 0.7–1.3% for game lines). Eight secure protected floors multiply to about 1.27x at the asks against a fair 1.50x; eight spread NO legs to about 1.39x against 1.48x. A protected floor is the most expensive way to buy a 96% leg. That is a price to know, not a reason to drop them: the standing rule requires protection on YES props, and this table is quotes only.

## 6. What the v2 lint says about the rules, in one table

| Leg type | Rule in the lint | Evidence through Dec 26 |
|---|---|---|
| Protected YES floor | secure only at ask 96c+ with a mid (own or fresh twin) of 0.90+ | 35 of 35 at 96c+; 181 of 207 at 90–96c, short on all four dates |
| Standard YES prop | blocked; route to the protected twin; `route_secure_px` says whether the twin qualifies | standard contract calibrated at its mid (911 legs, 92.0% against 92.4%) |
| Prop NO ceiling | secure when the book is tight and the mid is 0.90+ | 3,146 legs, 93.9% against 93.2%, four folds |
| Tail total NO, spread NO | same tier rule | CLA-261: 98 and 147 placed legs at 90c+, calibrated. Not in the as-of panel |
| Any leg with an empty book (bid under 30c) | blocked | 125 legs at a mean ask of 91.5c hit 33.6% |
| Any leg with a wide book | never secure | 82 legs, 85.4% against a 95.3% ask |
| Game-event series | usable with a warning, never secure | no graded legs |
| Capped rung | switch players; tighter rungs and the player's other props are withheld | switch 96.0%, tighter rung 87.7% |
| Model probability | carried, never used | section 5.3 |

## 7. Today's shadow rows (quotes only)

`shadow_pool_legs_20261227.jsonl`: 733 legs, each with its last pool quote before its own tip (quotes from 08:05 to 13:52 PT; median 77 minutes before tip). 669 legs are on the Dec 27 slate (28 games) and 64 on Dec 28 (11 games). Protected NBA legs carry the standard twin's quote in force at the protected quote's time where the tracker had one (287 of 364; 193 fresh and tight enough to use).

| Sport, class | Legs | Ask 0.90+ | Ask 0.96+ | Secure | Booster band |
|---|---:|---:|---:|---:|---:|
| NBA protected YES | 364 | 184 | 49 | 45 | 336 |
| NFL protected YES | 171 | 47 | 4 | 3 | 129 |
| NBA total / team total YES, NO | 33 | 33 | 21 | 33 | 33 |
| NBA spread NO | 42 | 41 | 41 | 41 | 42 |
| NBA moneyline YES | 5 | 1 | 0 | 1 | 5 |
| NFL total / team total YES, NO | 33 | 33 | 27 | 32 | 19 |
| NFL spread NO | 22 | 20 | 2 | 19 | 22 |
| NHL total / team total YES, NO | 35 | 21 | 8 | 8 | 15 |
| NHL spread NO | 19 | 3 | 0 | 1 | 18 |
| NCAAF totals, spread NO | 9 | 8 | 3 | 8 | 8 |
| All | 733 | 391 | 155 | 191 | 627 |

- No leg is blocked: the pool already holds only protected YES props and game lines. 87 legs have a wide quote (24 NBA and 42 NFL protected floors among them) and 19 sit at 99c.
- Only 48 of 535 protected floors are in the tier. 135 NBA and 43 NFL protected floors sit at 90–96c, the band that has run short.
- Pick lists (`shadow_picks_pool_20261227.jsonl`): Dec 27 `kalshi_secure` has 8 legs in 8 games from 176 candidates (lowest `p_leg` 0.98, naive chance all hit 0.868). Dec 27 `dabble16` has 16 legs in 15 games (lowest 0.975, 0.709), but 15 of the 16 are totals and spreads, which a Dabble player-prop slip cannot use; see the decision in section 11. Dec 28: `kalshi_secure` is `SHORT` with 3 legs; `dabble16` fills at a lowest `p_leg` of 0.865.

## 8. Forward tests: frozen, not graded

Results for games from Dec 27 onward are closed to research workers, so nothing below has been graded, and CLA-261's registered test (198 secure tracker legs, 183.6 predicted hits) is still unopened.

The pool shadow file was written at about 14:40 PT, after the first Dec 27 games had started. Every row uses a quote from before its own tip and no result was read, but to keep the record clean the predictions below count only the 514 legs whose tip is after 14:45 PT.

| Test | Legs | Predicted hits | Counts against |
|---|---:|---:|---|
| F1. Secure tier, totals and spreads (non-protected) | 92 | 87.9 at `p_leg` | fewer than 83 hits |
| F2. NBA protected YES at 96c+ in the tier | 40 | 38.1 at `p_leg` | more than 4 misses |
| F3. NBA protected YES at 90–96c | 132 | 122.1 at the ask, 119.7 at `p_leg`, 115.4 at the Dec 21–26 rate of 87.4% | this is a three-way comparison, no pass mark |
| F4. NFL protected YES at 90–96c | 16 | 14.6 at the ask, 14.3 at `p_leg` | first NFL evidence; too few legs for a verdict |
| F5. Capped-rung replay on the Dec 27 as-of rows | as generated by stage D | — | switch picks should out-hit tighter rungs |

When the lock is lifted, grading is one join of outcomes onto `ticker` and `side`, followed by the scoring program in the README. F1 to F4 overlap in games with the forward seeds of CLA-261, CLA-269, CLA-295 and CLA-298, so they are one slate of evidence, not several.

## 9. Prototype files and tests

Folder: `research/claude_architect/reports/CLA-306_scripts/`.

| File | What it is | Ran? |
|---|---|---|
| `stage_b_leg_lint_v2.jq`, `stage_d_picklists.jq`, `stage_c_ticket_lint_v2.jq` | the three v2 programs (stage A is CLA-261's) | yes, pasted inline (`jq -f` is refused) |
| `asof_in.jsonl`, `replay_asof_v2.jsonl` | 18,607 as-of legs, input and linted | output |
| `twq_dec27.jsonl`, `pool_in_20261227.jsonl`, `shadow_pool_legs_20261227.jsonl` | twin quotes, 733 pool legs with twin quotes, linted rows | output, quotes only |
| `shadow_ticket_legs_v2.jsonl`, `shadow_tickets_v2.jsonl` | 4,030 rows (85 headers, 3,945 legs) and 85 ticket rows | output |
| `cfg_default.json`, `cfg_p95.json`, `cfg_capexp.json` | stage D configs | input |
| `picks_asof_p100.jsonl`, `picks_asof_p95.jsonl`, `picks_asof_capexp.jsonl` | pick lists and cap rows on the as-of panel | output |
| `shadow_picks_pool_20261227.jsonl` | today's pick lists | output, ungraded |
| `res_asof_tier.json`, `res_anchor_sets.json` | the tables of sections 5.1 and 5.3 | output |
| `combo_eligibility_v2.py`, `test_combo_eligibility_v2.py`, `tests/` | Python port, unit tests, fixtures with jq-produced expected rows | **not executed** |
| `README.md` | commands and check values | |

The README also lists six scoring and summary programs (`score_*.jq`, `summarize_*.jq`) and the pool adapter (`adapter_pool_in.jq`).

### 9.1 Parity with CLA-261's v1 lint (executed)

| Check | Result |
|---|---|
| v2 on CLA-261's 1,295 Dec 27 tracker candidates against v1's `shadow_legs_20261227.jsonl` | 0 differing rows on all 42 shared fields, same row order; v2 adds 11 fields |
| v2 on CLA-261's 32 fixture legs against v1's expected rows | 1 row differs, as intended: the `KXNFLOT` NO leg goes from PASS and secure to WARN `class_unvalidated_for_tier` and not secure |
| Rounded against unrounded tier test, 18,607 as-of rows + 733 pool rows | 0 rows differ; 331 rows sit exactly at 0.90 (own mid 313, ask minus 3c 15, twin mid 3) |
| One-cent quote pairs probed at the 0.90 line (0.91/0.89, 0.92/0.88, 0.905/0.895, 0.915/0.885, 0.925/0.875, 0.935/0.865, 0.93 − 0.03, 0.91 − 0.01) | all evaluate to exactly 0.9 in doubles. Only a sub-cent quote (fixture row 35: ask 0.90004, bid 0.89994) separates the two tests, and no real row has one |

So v2 is a strict extension of v1: same answers on v1's fields, new fields added, and one deliberate change (the class guard).

### 9.2 Fixtures and expected rows (executed in jq)

Every expected file is the output of the saved stage pasted inline on the fixture input.

| Fixture | Rows | Expected | Covers |
|---|---:|---|---|
| `fixture_legs_v2.jsonl` | 49 | `expected_legs_v2.jsonl` | CLA-261's 32 legs; a real wide book (ask 0.94, bid 0.86) and a real empty book; the sub-cent row; game-event classes; twin age 30, 180 and 200; five route cases; tickers with and without a numeric last part; a decimal threshold |
| `fixture_picks_legs.jsonl` → `fixture_picks_in.jsonl` | 36 | three files, one per config | two invented slates (31 legs in 11 games; 5 legs in 3 games) |
| — `cfg_nocap.json` | | `expected_picks_nocap.jsonl` | eight-leg secure list, 16-leg Dabble list, short slate returns `DABBLE_NOT_16` with no legs |
| — `cfg_cap.json` | | `expected_picks_cap.jsonl` | one capped rung yields `rung_at_exposure_cap`, `same_rung_as_capped` (the protected-series row at the same threshold), two `tighter_rung_than_capped` rows, one `subject_capped` row, and a list that moves to a different player |
| — `cfg_p95.json` | | `expected_picks_p95.jsonl` | price cap; the first slate can no longer fill 16 |
| `fixture_ticket_v2.jsonl` + `fixture_outcomes.jsonl` | 33 + 6 | `expected_ticket_legs_v2.jsonl`, `expected_tickets_v2.jsonl` | CLA-261's `T_CLEAN` and `T_BAD`, plus `T_FRESH` and `T_LONG`: `registry_stale` on and off, `exp_miss_ge_2`, `class_unvalidated_leg`, return per dollar with and without a fill multiple |

Unit-test examples (expected values from the jq runs):

| Leg or list | Expected |
|---|---|
| `KXNFLOT-…` NO, ask 0.95, bid 0.93 | class `K_OTHER_NO`, WARN `class_unvalidated_for_tier`, `secure90_px` true, `secure90` false |
| Standard YES prop, own mid 0.90+, `route_ask` 0.96 | `route_status` `route_quoted`, `route_secure_px` true |
| Same, `route_ask` 0.95 | `route_secure_px` false |
| Same, no route quote | `route_status` `route_not_quoted` |
| `KXNBA2DPROT-…` (no numeric last part) | `threshold_tk` null, `ladder_key` null |
| Points NO ladder with rungs 30, 35, 40 for one player, the 40 rung capped | 40: `rung_at_exposure_cap` (rank 1); the protected-series row at 40: `same_rung_as_capped`; 35 and 30: `tighter_rung_than_capped` (ranks 2 and 3); the same player's rebounds NO leg: `subject_capped` only; the pick list takes another player |
| Protected YES, ask 0.97, bid 0.94, twin 0.90 / 0.88 aged 30 minutes | anchor 0.89 from `twin_mid`, not secure. With the twin aged 200 minutes: anchor 0.955 from `own_mid`, secure (see the limits) |
| NO ceiling, ask 0.90004, bid 0.89994 (sub-cent, synthetic) | anchor rounds to 0.9000, secure; the one row where v1 and v2 disagree |
| Slate with 5 legs in 3 games | `dabble16` status `DABBLE_NOT_16`, `n` 0, no legs |
| Wide book, ask 0.94, bid 0.86 | anchor 0.91 from `ask_minus_3c`, `secure90_px` true, `secure90` false |

### 9.3 Python port (not executed)

`combo_eligibility_v2.py` ports stages A, B v2, C v2 and D with a command line (`registry`, `lint`, `tickets`, `picks`). `test_combo_eligibility_v2.py` holds 43 tests:

| Group | Tests | What they assert |
|---|---:|---|
| Fixture parity | 8 | the port reproduces every expected file above and the 167-row registry, row for row, including key order |
| Direct examples | 26 | rounding helpers, the 0.90 line, game-event classes, the twin-age rule, the protected 96c rule, route fields, thresholds and ladder keys, cost fields, the CLA-261 rules that must not move, that the model probability never moves `p_leg`, rung ranks on both sides, cap states, the pick moving to a different player, Dabble exactly 16 or empty, one leg per game, the price cap, tie order, ticket warnings and cost fields |
| Data parity | 9 | the port reproduces the four linted files in this folder (1,295, 18,607, 733 and 4,030 rows), the 85 ticket rows and the four pick-list files; each skips if a file is missing |

The stage B values asserted in the direct examples come from a jq run (`tests/fixture_examples.jsonl`, 20 legs, with `expected_examples.jsonl`). Two stage D examples have no jq run behind them and were derived by reading the program: YES-side rung ranks with a capped middle rung, and pick order on ties.

Desk-check of CLA-261's v1 port (`CLA-261_scripts/combo_eligibility.py`), done by reading it against the v1 jq while writing the v2 port:

- No logic difference was found: reason order, anchor rule, tier rule, ticket arithmetic and key order all match the v1 jq.
- One crash path: `build_registry` raises `KeyError` when a series-table row lacks `sport` or `yes_only`, where jq reads null. The v2 port uses `.get`.
- The command-line output is JSON-equal to the jq output, not byte-equal (`1.0` against `1`). The tests compare parsed JSON, so this does not matter to them.
- Only the first 120 lines of the v1 test file were read.

This is a reading, not a run, for both ports.

First step for whoever picks this up: from the scripts folder run `python3 -m unittest test_combo_eligibility_v2 -v`. Until that passes, the jq programs are the reference implementation.

## 10. Promotion criteria and the testing ledger

Nothing in this brief is proposed for live tickets. The gates below are for moving pieces from shadow to use, and every one needs Blaine's yes.

| Component | Gate | Evidence needed |
|---|---|---|
| v2 stages as shadow output | now | none; writes files only |
| Structural BLOCK reasons as hard pre-bet blocks | after the Python tests pass and three slates of shadow rows are read by hand with no wrong block | rule compliance; no hit-rate bar |
| Cap rule (`switch_player`) in the builder | after the Python tests pass | it enforces a standing rule; the replay in 5.6 shows it costs no hit rate |
| `secure90` as the builder's 90% tier, NO ceilings | at least 400 secure legs graded after Dec 27 over at least 5 slates and 60 games | hit rate 92% or more; game-clustered one-sided 95% lower bound 90% or more; gap to mean `p_leg` within 2 points; Brier of `p_leg` no worse than the ask |
| `secure90` for totals and spreads | at least 200 graded legs over 40 games | same bars; the as-of panel holds none, so today's 143 such legs are the first full-quote sample |
| Protected YES at 96c+ | at least 100 legs over 40 games, NBA and NFL separately | at most 5 misses in 100; NFL needs its own 40 legs |
| Protected YES below 96c | stays outside the tier | re-open only if 200 new legs at 94–96c hit 93% or more |
| `dabble16` list | 10 slates of 16 matched Dabble lines | leg hit rate within 2 points of mean `p_leg`; this cannot be checked from Kalshi quotes alone |
| Any claim of edge from these stages | forward game-clustered t ≥ 3.0, paper-tested on single contracts first | none is made here |
| Demotion | two consecutive windows of 200 secure legs under 90% | tier returns to shadow |

Looks taken in this brief, for the multiple-testing ledger (I did not edit the ledger file): secure tier pooled (1), four folds (4), two sports (2), three price bands (3), wide-quote cell (1), routed YES props (1), booster band (1), pick lists (4), cap replay (1), anchor sets (6), ticket misses (1). 25 looks. Largest |z|: 2.5 (the 0.90–0.93 band), which is about what 25 looks produce by chance. No look is a promotion candidate.

## 11. Decisions for Blaine

1. **Release of Dec 27 results for grading.** At least nine briefs from today hold frozen Dec 27 predictions (this one, CLA-261, 268, 269, 270, 274, 277, 295, 298, 299). One release grades them all. Until then the 96c protected rule and the tier have no out-of-sample test.
2. **Should the Dabble list be player props only?** Stage D ranks every `dabble_ok` leg, so on a mixed pool it fills with totals and spreads. If Dabble slips are props only, the builder should pass only prop rows (no code change), and the list will be thinner and lower-priced than the tables in 5.5 suggest.

## 12. Limits

- The as-of panel is NBA and NHL props only, so the full-quote tier test covers NO ceilings. Totals and spreads rest on CLA-261's placed-leg replay (no bids).
- The panel dates overlap the dates on which the thresholds were chosen. Only legs graded after Dec 26 will be out of sample.
- Protected-floor evidence is NBA, four dates, 34 games. Nothing is known about NFL protected floors.
- Twin quotes come from the tracker, which re-quotes a leg every hour or two (today: found for 287 of 535 protected legs, 70 older than 180 minutes, 24 wider than 5c). The 180-minute staleness limit is a judgment, not a fitted value.
- Two consequences of mixing a protected quote with an older twin quote, both found when the stage files were checked. On 4 of today's 193 twin-anchored rows the twin mid is above the protected ask, so `p_leg` exceeds the ask and `half_spread_cost` is negative. And two protected legs are secure through their own mid while their twin quote, too wide to use, has a mid below 0.90. A production version should cap a protected leg's anchor at its own ask and should refuse the tier when any twin quote, usable or not, has a mid below 0.90. Neither rule is in the v2 stage.
- `half_spread_cost` is a true half-spread only on `own_mid` rows. On `ask_minus_3c` rows it is the fixed haircut in log terms.
- A 99c leg keeps `secure90` (the maker-risk code is a warning), so with the default config such legs sort to the top of both pick lists; 19 of today's pool legs are in that state. Set `p_max` to keep them out.
- Ladders exist only for props whose ticker ends in a number. Totals, team totals and spreads carry the line inside another part of the ticker, so stage D gives them no rung rank and no tighter-rung protection. The standing rule is worded for player ceilings; extending it to total and spread ladders needs a line parser per series.
- Stage D matches `capped` entries as exact `ticker|side` strings with the side in lower case and ignores an entry it cannot match, without a message.
- `secure90_px` is price-only and is true on wide and empty books whose ask minus 3c reaches 0.90. Use `secure90` wherever a bid exists; `n_secure90_px` on a ticket counts blocked legs too.
- The empty-book test is "bid under 30c" whatever the ask. It was built for legs priced 80c and up, and it misfires on cheap legs: a fixture leg quoted 12c / 10c is blocked as an empty book. No parlay anchor is priced there, but a production version should require a high ask as well (for example ask 50c or more) before calling a book empty.
- `registry_stale` compares the snapshot date with the ticket's slate label. The ticket placed at 21:09 PT on Dec 26 for Dec 27 games is labelled Dec 26, so it is not flagged.
- The registry is still the Dec 26, 5:00 PM PT snapshot. A ticket labelled with a Dec 27 or Dec 28 slate would carry `registry_stale`.
- Stage D treats a cap as all-or-nothing per rung and does not track dollars; exposure accounting belongs to the builder (CLA-298 has a per-unit exposure ledger). It applies the same `capped` list to the Dabble list.
- Pick lists and ticket probabilities assume independent legs. One leg per game removes most same-game dependence from `kalshi_secure`; `dabble16` allows two per game.
- The pick-list replay has 8 to 17 fully graded lists per row; the clean-ticket counts are anecdotes at that size.
- "Share of multiple kept" uses class means and today's quotes only.
- The Python port has not been run. Until it passes its tests the jq programs are the reference implementation.

## 13. Reproduction

`CLA-306_scripts/README.md` lists every command with its input and output files and the check values to compare against (16,945 graded legs; secure 3,146 at 0.9387; 0 rounding flips in 19,340 rows; empty books 42 of 125; pool 733 legs with 191 secure; cap replay 130 capped, 134 tighter rungs withheld; tickets 547 missed against 502.8 expected).
