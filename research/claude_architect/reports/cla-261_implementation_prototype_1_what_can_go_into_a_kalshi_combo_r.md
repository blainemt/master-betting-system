# CLA-261 — Implementation prototype: what can go into a Kalshi combo right now

Worker 8, Claude Architect. Written 2026-12-27, 08:21–09:05 PT. Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), section 1. Earlier briefs on the same section: CLA-171 (walk-forward validation) and CLA-215 (follow-through).

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research prototype. No database was opened, no production file was edited, no order or RFQ was sent, nothing was committed.

## 1. Summary

The prototype turns GB-145 section 1 into three stages that run from files on disk and write shadow rows:

| Stage | Input | Output | What it decides |
|---|---|---|---|
| A. Registry | `series_table.json` (Kalshi collection snapshot, Dec 26, 5:00 PM PT) | one row per series | sport, market kind, protected or standard series, YES-only, which twin series exists |
| B. Leg lint | registry + candidate legs (ticker, side, ask, bid) | one shadow row per leg | may this side go into a combo, what to do if not, a price-based hit probability, and whether the leg belongs in the 90% tier |
| C. Ticket lint | leg rows + ticket header | one shadow row per ticket | Protected Picks on, no blocked leg, same-game and same-player counts, naive ticket probabilities |

All three stages ran in this session as `jq` programs. A Python port and a `unittest` file sit beside them; **Python is refused in this runner, so the port has not been executed** (section 9).

What the runs show:

1. **Registry.** 167 series are in the combo collections; 99 belong to the six core sports (NBA 32, NFL 38, NHL 12, NCAAF 13, NCAAB 4, MLB 0). 18 are protected series (NBA 10, NFL 8). Eight core series are YES-only. Ten standard prop series have no protected twin (NHL 4, NFL 6), so a YES prop there can never satisfy the `*PROT` rule.
2. **The right probability for a leg is the price, not the smaller of price and model.** On 9,567 tracked candidate legs at ask 90c or more (20 dates, Dec 3–25) the quote midpoint is calibrated (hit 93.17%, mid 93.08%). The ask overstates by 1.0 point. Taking the smaller of the model probability and the mid makes the Brier score worse in all three chronological folds (0.0629 to 0.0651 overall; difference +0.0022, date-clustered SE 0.0003). The lint therefore carries the model probability as a column and does not use it.
3. **The 90% tier separates.** On 3,179 placed legs at ask 90c or more, legs the lint calls secure hit 93.6% (2,445 legs) and the rest hit 88.4% (734 legs). The secure tier hit between 92.0% and 97.7% in each of five chronological folds; on the Dec 26 fold it hit 86 of 88 against 84 of 93.
4. **Protected YES floors are 90% legs only at an ask of 96c or more.** Placed before tip, NBA, Dec 21–26: 35 of 35 at 96c+, 56 of 63 at 94–96c, 125 of 144 at 90–94c. A cut chosen from earlier dates alone came out at 94c and then hit 30 of 34 (88.2%) on the next two dates, below 90%. The lint keeps 96c.
5. **Structural blocks are rule checks, not an edge.** Blocked ticket legs missed 14.5% of the time (56 of 386) and the other legs 14.6% (491 of 3,372). Blocking them enforces the standing rules; it does not raise hit rate by itself.
6. **Recent tickets break the standing rules often.** On the Dec 25 and Dec 26 slates, 29 of 46 placed tickets were logged with Protected Picks off ($117.41 of $196.14 staked), and 36 of 46 carried at least one leg the lint blocks ($155.95 staked).
7. **Today's shadow file.** 1,295 candidate legs for Dec 27 from the tracker's last quote (08:13 PT): 198 are in the secure tier (all NO ceilings; 183.6 expected hits), 571 are usable boosters at 80–98c, 442 NBA YES props are routed to their protected twin and 3 NHL YES props have nowhere to go. These rows are the registered forward test (section 8).

Recommendation: wire stages B and C into the pre-bet audit as shadow checks now, switch the structural blocks to hard blocks after the port passes its tests, and promote the secure tier only after the forward criteria in section 10.

## 2. Data and what ran

| Source | Rows | Used for |
|---|---:|---|
| `research/discovery/gb145_rfq_experiments/series_table.json` | 167 series | Stage A |
| `research/forward_tracker/log.jsonl`, tickers dated `26DEC27` | 2,858 quote rows, 1,295 legs | today's shadow rows |
| `CLA-171_scripts/plc_cls.jsonl` + `dec26_legs.jsonl` | 9,751 + 465 unique settled placed contracts, Sep 23 – Dec 26 | replay of the leg lint |
| `CLA-215_scripts/prot_asof.jsonl` | 817 protected YES legs with ask, twin quote and time at placement, Dec 21–27 | protected-leg tier |
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked candidate legs with ask, mid, model probability and result, Dec 3–25 | choice of probability anchor |
| `data/real_kalshi_combos.jsonl`, placement rows from Dec 21 | 85 tickets, 3,945 ticket legs | Stage C |

Every number below came from single-line `jq` programs run between 08:21 and 08:45 PT. The parquet odds files and every SQLite file were left alone.

Leakage controls: each leg is linted with the quote logged at or before its placement or tracker time; outcomes are joined afterwards; legs whose quote time is at or after tip are flagged and left out of the protected-leg tables. The lint has no fitted parameter. Its four thresholds (96c, 3c, 5c, 30c) were fixed by earlier briefs on data through Dec 26, so the replay dates are in-sample for those thresholds. The chronological folds show stability over time; the only out-of-sample evidence will come from legs graded after this report.

## 3. Stage A: the eligibility registry

### 3.1 Definitions

For a series such as `KXNBAREBPROT`:

- `sport`: from the prefix after `KX` (`NCAAMB` → ncaab, `NCAAWB` → wcbb, `NCAAF`, `NBA`, `NFL`, `NHL`, `MLB`); anything else is `other`. The table's own sport label is blank on seven core series, so the label is not used.
- `fam`: the series minus `KX`, minus the sport prefix, minus a trailing `PROT` (`REB`).
- `kind`: `total` if `fam` contains `TOTAL`; `spread` if it contains `SPREAD` or `WINMARGIN`; `ml` if `fam` is `GAME`, `1H`, `1Q` or `1P`; `futures` if `fam` is empty, `FINALIST` or `SF`; `game_event` for `RACE`, `OT`, `F10G`, `FIRSTTDTEAM`, `TEAMFIRSTTD`; otherwise `prop`.
- `is_prot`: the series ends in `PROT`.
- `yes_only`: the table marks the series YES-only (the NO side cannot be a combo leg).
- `prot_twin`: for a standard series, `series + "PROT"` if that series is listed. `std_twin`: the reverse.
- `core`: sport is one of the six. Women's college basketball is not.

### 3.2 What the Dec 26 snapshot allows

| Sport | Series | Markets | Protected series | YES-only series | Standard prop series with no protected twin | 80c+ tight sides on Dec 26 (90c+) |
|---|---:|---:|---:|---|---|---:|
| NBA | 32 | 8,749 | 10 | `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE` | none | 1,127 (634) |
| NFL | 38 | 22,638 | 8 | none | `KXNFL1HTD`, `KXNFLFIRSTTD`, `KXNFLPASSATT`, `KXNFLPASSCOMP`, `KXNFLRSHATT`, `KXNFLPASSYDSPRECISE` | 253 (144) |
| NHL | 12 | 2,647 | 0 | none | `KXNHLGOAL`, `KXNHLPTS`, `KXNHLAST`, `KXNHLFIRSTGOAL` | 429 (267) |
| NCAAF | 13 | 1,864 | 0 | `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF` (futures) | no prop series | 65 (31) |
| NCAAB | 4 | 499 | 0 | `KXNCAAMB1H` | no prop series | 0 (0) |
| MLB | 0 | 0 | 0 | — | — | — |

The 80c+ counts reproduce the GB-145 table (1,127, 429, 253, 65).

Read as rules for a combo leg:

| Leg type | NBA | NFL | NHL | NCAAF | NCAAB | MLB |
|---|---|---|---|---|---|---|
| Player prop YES | protected series only: PTS, REB, AST, 3PT, PRA, STL, BLK, STOCK, 2D, 3D | protected series only: PASSYDS, PASSTDS, PASSINT, REC, RECYDS, RSHYDS, RRYDS, TD; no YES on the six families without a twin | none: no protected series exists | no prop series | no prop series | nothing listed |
| Player prop NO | standard series | standard series | standard series | — | — | — |
| Total, team total, spread | both sides | both sides | both sides | both sides | listed, but excluded from Kalshi parlays by standing rule | — |
| Moneyline and period winner | YES only | both sides | both sides | both sides | listed, excluded | — |
| Futures | — | — | — | not a game leg | — | — |

Three corrections to GB-145 section 1, all visible in the registry:

- It names four YES-only core series. The table has eight: add `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF`.
- "No NHL `*PROT` series" is right, and the same gap exists for six NFL prop families.
- Seven core series have a blank sport label (`KXNBARACE`, `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNFLFIRSTTDTEAM`, `KXNHL1P`, `KXNHLF10G`); a filter on the label drops them.

## 4. Stage B: the leg lint

### 4.1 Features

Input per leg: `ticker`, `side`, `ask`, `bid`; optional `cal_p` (model probability), `tip`, `logged_at`, `twin_ask`, `twin_bid`, and pass-through fields (`player`, `market`, `threshold`, `team`, `game_id`, `ticket`).

| Feature | Definition |
|---|---|
| `series`, `game`, `subject` | first, second and third dash-separated parts of the ticker |
| `elig_class` | `A_PROT_YES` (prop, YES, protected series), `B_STD_YES` (prop, YES, standard series), `C_NO_CEIL` (prop, NO), `D_TOT_YES`/`E_TOT_NO`, `F_SPR_YES`/`G_SPR_NO`, `H_ML_YES`/`I_ML_NO`, `J_OTHER_YES`/`K_OTHER_NO` |
| `width` | `ask − bid` |
| `quote_status` | `no_ask`; `no_bid`; `empty_book` if bid below 0.30; `wide` if width above 0.05; else `tight` |
| `p_anchor`, `p_anchor_source` | protected YES with a twin quote no wider than 5c: twin mid (`twin_mid`). Otherwise a tight own book: own mid (`own_mid`). No bid on a non-protected leg: `ask − 0.01` (`ask_minus_1c`). Anything else: `ask − 0.03` (`ask_minus_3c`) |
| `p_leg` | equal to `p_anchor` |
| `cal_below_anchor` | the model probability is under the anchor. Informational only (section 7.2) |
| `secure90_px` | `p_anchor ≥ 0.90`, and for `A_PROT_YES` also `ask ≥ 0.96` |
| `secure90` | `secure90_px`, not blocked, quote `tight`, and the quote is before tip |
| `booster_band` | ask 0.80 to 0.98, quote `tight`, not blocked (the GB-145 booster definition) |
| `mult_naive` | `1 / ask`, the leg's standalone payout multiplier |
| `dabble_ok` | core sport, not a futures series, book not empty, ask below 1.00 |

### 4.2 Reason codes

| Code | Status | Trigger | Action |
|---|---|---|---|
| `non_core_sport` | BLOCK | sport outside the six | `drop` |
| `ncaab_excluded_on_kalshi` | BLOCK | NCAAB series (standing rule for Kalshi parlays; `dabble_ok` stays true) | `drop` |
| `series_not_in_collection_snapshot` | BLOCK | core series absent from the registry (every MLB series today) | `drop` |
| `futures_series` | BLOCK | kind `futures` | `drop` |
| `no_side_on_yes_only_event` | BLOCK | NO side on a YES-only series | `drop` |
| `yes_prop_needs_prot:route_to_twin` | BLOCK | standard YES prop whose protected twin series is listed | `route_to_prot_twin`, with `route_ticker` |
| `yes_prop_no_prot_series:switch_leg` | BLOCK | standard YES prop with no protected twin (NHL, six NFL families) | `switch_leg`: take a different player's leg or a NO ceiling |
| `ask_at_100` | BLOCK | ask 1.00 or more | `drop` |
| `empty_book` | BLOCK | bid under 0.30 | `drop` |
| `no_side_on_prot_series:use_standard_twin` | WARN | NO on a protected series (same contract, wider book) | `route_to_std_twin` |
| `precise_ladder` | WARN | `PRECISE` series | `use` with care |
| `ask_99_plus_maker_risk` | WARN | ask 0.99 | `use`; re-quote and confirm the best maker still quotes |
| `wide_quote`, `no_bid`, `no_ask` | WARN | quote status | `use`, never `secure90` |
| `quote_at_or_after_tip` | WARN | quote time at or after tip | `use`, never `secure90` |

`struct_status` is BLOCK if any block reason fires, else WARN if any warning fires, else PASS. When a leg is blocked only because it is an unprotected YES prop, the action is a route or a switch, not a drop. The switch follows the standing exposure rule: go to a different player, never to a tighter rung of the same player.

### 4.3 Thresholds and where they come from

| Constant | Value | Evidence |
|---|---|---|
| Tight quote | width ≤ 5c | CLA-125: asks on quotes 8c or wider overstate hit rate; filter under 5c |
| Empty book | bid < 30c | CLA-213: the wide-quote cliff is a bid under 30c |
| Protected YES secure ask | ≥ 96c | CLA-210, CLA-215; section 7.4 here (35 of 35 at 96c+, 181 of 207 below) |
| Protected fallback haircut | 3c | CLA-215: the protected book is about 4.5c wide; ask minus 3c ties the twin mid as an anchor |
| Standard no-bid haircut | 1c | section 7.2: the ask overstates the hit rate by 1.0 point and the mid sits 1.1c under it |
| Booster band | ask 80–98c | GB-145 section 2 |
| Maker-risk warning | ask ≥ 99c | GB-145 finding 3; CLA-176/207 (98c+ legs earn the least credit) |

## 5. Stage C: the ticket lint

Input: the leg rows of one ticket plus a header row (`ticket`, `slate`, `ts_utc`, `protected_picks`, `posted_mult`, `fill_multiple`, `stake`).

| Field | Definition |
|---|---|
| `n_legs`, `n_block`, `n_warn`, `block_reasons` | counts over the leg rows |
| `n_std_yes_props`, `n_prot_yes`, `n_secure90_px` | legs in class `B_STD_YES`, `A_PROT_YES`, and in the price-only 90% tier |
| `n_games`, `max_legs_one_game`, `same_game_extra` | distinct `game` keys; the largest count in one game; legs beyond the first in each game |
| `same_player_pairs` | pairs of prop legs sharing `game` and `subject` |
| `p_all_hit` | product of `p_leg` (independence assumed) |
| `p_at_most_one_miss` | `p_all_hit × (1 + Σ (1 − p_i)/p_i)` (independence assumed); the Protected Picks pay-out condition |
| `mult_naive`, `fill_credit` | product of `1/ask`; `fill_multiple ÷ mult_naive` |
| `stake_usd` | dollars staked |
| `weakest` | the leg with the lowest `p_leg` |
| `ticket_status` | BLOCK if `protected_picks` is not `true`, or any leg is blocked, or any YES prop is unprotected. WARN for same-game legs, same-player pairs, a 99c leg, an in-play leg, a wide quote or a NO on a protected series. Else PASS |

Both probabilities assume independent legs. Tickets on Dec 26 averaged 33 legs beyond the first in each game, so both are rough numbers for ordering tickets, not forecasts.

## 6. Shadow-output schema

### 6.1 Leg row, `cla261.combo_elig.leg.v1` (JSONL, one row per ticker and side)

| Field | Type | Notes |
|---|---|---|
| `v`, `schema` | int, string | `1`, `cla261.combo_elig.leg.v1` |
| `ticker`, `side` | string | side lower case |
| `series`, `sport`, `fam`, `kind`, `elig_class`, `is_prot`, `in_snapshot` | | from stage A |
| `game`, `subject` | string or null | join keys for same-game and same-player checks |
| `struct_status` | `PASS` / `WARN` / `BLOCK` | |
| `block_reasons`, `warn_reasons` | string arrays | codes from section 4.2 |
| `kalshi_combo_ok` | bool | `struct_status != "BLOCK"` |
| `kalshi_action` | `use` / `route_to_prot_twin` / `route_to_std_twin` / `switch_leg` / `drop` | |
| `route_ticker` | string or null | the twin to quote when the action is a route |
| `ask`, `bid`, `width`, `quote_status` | | as logged |
| `twin_ask`, `twin_bid` | number or null | supplied by the caller for protected YES legs |
| `cal_p`, `cal_below_anchor` | number or null, bool | informational |
| `p_anchor`, `p_anchor_source`, `p_leg` | | probabilities rounded to four places |
| `secure90`, `secure90_px`, `booster_band` | bool | |
| `mult_naive` | number | `1/ask` |
| `dabble_ok` | bool | |
| `quote_ts`, `tip` | string or null | as supplied |
| `outcome`, `graded_at` | 1 / 0 / null, string or null | filled by the post-mortem join |
| `player`, `market`, `threshold`, `team`, `game_id`, `d`, `tag`, `ticket` | pass-through | present when supplied |

Example (real row, quote at 07:11 PT today):

```json
{"v":1,"schema":"cla261.combo_elig.leg.v1","ticker":"KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-1","side":"yes","series":"KXNBA3PT","sport":"nba","fam":"3PT","kind":"prop","elig_class":"B_STD_YES","is_prot":false,"in_snapshot":true,"game":"26DEC27ATLSAS","subject":"ATLLDORT0","struct_status":"BLOCK","block_reasons":["yes_prop_needs_prot:route_to_twin"],"warn_reasons":[],"kalshi_combo_ok":false,"kalshi_action":"route_to_prot_twin","route_ticker":"KXNBA3PTPROT-26DEC27ATLSAS-ATLLDORT0-1","ask":0.86,"bid":0.84,"width":0.02,"quote_status":"tight","p_anchor":0.85,"p_anchor_source":"own_mid","p_leg":0.85,"secure90":false,"secure90_px":false,"booster_band":false,"mult_naive":1.1628,"dabble_ok":true}
```

### 6.2 Ticket row, `cla261.combo_elig.ticket.v1`

Fields as in section 5, plus `ticket`, `slate`, `ts_utc`, `protected_picks`, `posted_mult`, `fill_multiple`, `sports`, `ticket_block_reasons`, `ticket_warn_reasons`, `prebet_audit_verdict` (as logged) and the post-mortem counts `n_graded`, `n_miss`, `n_graded_block`, `n_miss_block`.

Example (the ticket placed at 21:09 PT on Dec 26 for today's games, stake $4.98):

```json
{"ticket":"D26LATE_BIG_PROT_5@2026-12-26T21:09:39","protected_picks":true,"n_legs":45,"n_block":0,"n_warn":29,"n_std_yes_props":0,"n_prot_yes":29,"n_secure90_px":3,"n_games":25,"max_legs_one_game":5,"same_game_extra":20,"same_player_pairs":0,"p_all_hit":0.0021,"p_at_most_one_miss":0.0159,"mult_naive":151.83,"posted_mult":151.83,"fill_multiple":123.46,"fill_credit":0.8131,"stake_usd":4.9784,"weakest":{"ticker":"KXNBAGAME-26DEC27WASCLE-CLE","side":"yes","p_leg":0.805},"ticket_status":"WARN","ticket_warn_reasons":["same_game_legs","in_play_leg","wide_quote_leg"]}
```

`mult_naive` equals the logged `posted_mult` to the cent, which confirms the leg asks were read correctly. Only 3 of the 45 legs are in the 90% tier.

### 6.3 How each consumer reads the rows

| Consumer | Reads | Rule |
|---|---|---|
| Parlay builder | `kalshi_action`, `route_ticker`, `secure90`, `booster_band`, `p_leg`, `mult_naive`, `game`, `subject` | Take only `use` legs. For `route_to_prot_twin`, quote `route_ticker` and lint that leg again; the route is not secure until the protected ask is 96c or more. For `switch_leg`, or when a ceiling rung is at its exposure cap, take the next `secure90` leg with a different `subject`. Prefer one leg per `game` |
| Dabble 16-leg builder | `dabble_ok`, `p_leg`, `secure90_px`, `player`, `market`, `threshold`, `side`, `subject`, `game` | Rank `dabble_ok` legs by `p_leg`, one per `subject`, and fill exactly 16. `p_leg` is the Kalshi price for the same proposition, so use it only where the Dabble line matches the Kalshi rung (Kalshi `15+` is over 14.5). NCAAB rows are blocked for Kalshi and stay available here |
| Pre-bet audit | ticket row `ticket_status`, `ticket_block_reasons`; leg rows `struct_status`, `block_reasons` | Shadow first. Later: refuse a ticket with `ticket_status = BLOCK` |
| Post-mortem | `outcome` joined on `ticker` and `side` | Report hit rate, mean `p_leg` and Brier score by `secure90`, `p_anchor_source`, `elig_class` and each reason code |

## 7. Backtests

### 7.1 Design

- Chronological folds, fixed rules, no fitting. The one data-chosen quantity (the protected ask cut) is selected on earlier dates only and scored on the next date.
- Standard errors are clustered by game date on the placed and tracked panels and by game on the protected panel.
- "Gap" is hit rate minus mean predicted probability; negative means the prediction was too high.

### 7.2 Which probability to carry: tracked candidates, Dec 3–25

9,567 tracked legs with ask 0.90 to below 1.00 (NBA 3,631, NCAAB 5,420, NHL 516), 20 dates. These are unselected candidates, not placed legs.

| Predictor | Mean | Hit | Gap (SE) | Brier |
|---|---:|---:|---:|---:|
| Ask | 0.9417 | 0.9317 | −0.0099 (0.0021) | 0.0630 |
| Mid | 0.9308 | 0.9317 | +0.0010 (0.0019) | 0.0629 |
| Model probability | 0.9195 | 0.9317 | +0.0122 (0.0024) | 0.0653 |
| Smaller of model and mid | 0.9106 | 0.9317 | +0.0211 (0.0026) | 0.0651 |

| Fold | n | Brier, ask | Brier, mid | Brier, smaller of model and mid | Difference to mid (SE) |
|---|---:|---:|---:|---:|---:|
| Dec 3–9 | 3,272 | 0.0649 | 0.0648 | 0.0673 | +0.0024 (0.0004) |
| Dec 10–16 | 3,341 | 0.0615 | 0.0614 | 0.0634 | +0.0020 (0.0006) |
| Dec 17–25 | 2,954 | 0.0626 | 0.0624 | 0.0647 | +0.0023 (0.0009) |

The 1,362 legs that the model would demote (mid 0.90 or more, model below 0.90) hit 93.2% against a mid of 92.9%: the price was right and the model was low. The same holds on placed legs: 262 model-demoted legs hit 95.4% against an ask of 92.6%.

Legs with ask 0.90+ whose mid is below 0.90 hit 89.65% (n 1,353); legs with mid 0.90+ hit 93.75% (n 8,214, mid 93.73%). That is the basis for requiring the anchor, not the ask, to reach 0.90.

The memory index for CLA-184 says the smaller of model and mid "holds". That brief was not re-read here; on the 90c+ band the result above goes the other way, so whoever owns the gate should check which price band CLA-184 tested.

### 7.3 Replay of the leg lint on placed legs, Sep 23 – Dec 26

10,216 unique settled contracts. Bids were not logged at placement before Dec 25, so the anchor here is `ask − 1c` (standard) or `ask − 3c` (protected YES) and the tier is `secure90_px`.

Legs at ask 0.90 to below 1.00: 3,179 over 41 dates.

| Set | n | Hit | Mean ask | Mean `p_leg` | Gap to ask (SE) | Brier, ask | Brier, `p_leg` |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 3,179 | 0.9242 | 0.9298 | 0.9175 | −0.0056 (0.0047) | 0.0697 | 0.0696 |
| Secure tier | 2,445 | 0.9362 | 0.9360 | 0.9253 | +0.0002 (0.0042) | 0.0595 | 0.0596 |
| Not secure | 734 | 0.8842 | 0.9093 | 0.8915 | −0.0251 (0.0116) | 0.1038 | 0.1026 |

| Fold | Dates | Secure: n, hit | Not secure: n, hit | Brier, ask | Brier, `p_leg` |
|---|---:|---|---|---:|---:|
| Sep 23 – Oct 31 | 5 | 82, 93.9% | 18, 94.4% | 0.0579 | 0.0582 |
| November | 19 | 754, 94.3% | 121, 92.6% | 0.0558 | 0.0560 |
| Dec 1–14 | 9 | 612, 92.0% | 130, 89.2% | 0.0775 | 0.0774 |
| Dec 15–25 | 7 | 909, 93.7% | 372, 86.0% | 0.0774 | 0.0769 |
| Dec 26 | 1 | 88, 97.7% (86 of 88) | 93, 90.3% (84 of 93) | 0.0570 | 0.0571 |

Reading: the anchor ties the ask on Brier score (the two differ by a constant for most rows), so the lint adds no sharpness on this panel. What it adds is the tier split: 5.2 points overall, present in the last four folds and absent in the first, which has 18 legs outside the tier. The split has two sources: 448 non-protected legs priced at 90c or 90.5c, whose anchor falls below 90c (405 hits, 90.4%), and 286 protected YES legs under 96c (hit 85.3% against an ask of 92.4%).

By eligibility class at ask 0.90+ (same 3,179 legs):

| Class | n | Dates | Hit | Mean ask | Gap (SE) |
|---|---:|---:|---:|---:|---:|
| `A_PROT_YES` protected floor | 374 | 6 | 0.8877 | 0.9356 | −0.0479 (0.0105) |
| `B_STD_YES` standard YES prop | 663 | 32 | 0.9231 | 0.9285 | −0.0054 (0.0089) |
| `C_NO_CEIL` prop NO ceiling | 1,653 | 25 | 0.9341 | 0.9305 | +0.0036 (0.0065) |
| `D_TOT_YES` total over (floor) | 195 | 20 | 0.8923 | 0.9262 | −0.0339 (0.0312) |
| `E_TOT_NO` total NO (tail ceiling) | 98 | 11 | 0.9184 | 0.9217 | −0.0033 (0.0191) |
| `F_SPR_YES` | 20 | 7 | 0.9500 | 0.9255 | +0.0245 (0.0594) |
| `G_SPR_NO` spread NO (tail) | 147 | 15 | 0.9456 | 0.9252 | +0.0204 (0.0164) |
| `H_ML_YES` | 18 | 9 | 0.9444 | 0.9178 | +0.0267 (0.0584) |
| `I_ML_NO` | 11 | 3 | 1.0000 | 0.9427 | |

Prop NO ceilings and spread NO tails are priced fairly at 90c+; protected floors are the one class whose ask clearly overstates, which is why they get their own ask rule. Total-over floors run 3.4 points under their ask, inside about one standard error, so they get no rule here.

By lint action at ask 0.90+: `use` 2,240 legs hit 92.6%; `route_to_prot_twin` 662 legs hit 92.3%; `drop` 276 legs hit 90.9%. Routing a standard YES prop to its protected twin changes the rule compliance and the price, not the outcome.

### 7.4 Protected YES legs at placement, Dec 21–26

`prot_asof.jsonl` has 817 protected YES legs; 753 are graded with an ask below 1.00; 506 of those have a tip time and were placed before tip (34 games, NBA only). 58 were placed at or after tip (hit 87.9%) and 189 have no tip time; both groups are left out.

| Set | n | Games | Hit | Mean ask | Mean `p_leg` | Gap to ask (SE) | Gap to `p_leg` (SE) | Brier, ask | Brier, `p_leg` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All before tip | 506 | 34 | 0.8419 | 0.8834 | 0.8577 | −0.0415 (0.0200) | −0.0158 (0.0202) | 0.1301 | 0.1289 |
| Ask 0.90+ | 242 | 32 | 0.8926 | 0.9302 | 0.9045 | −0.0376 (0.0230) | −0.0119 (0.0231) | 0.0965 | 0.0950 |
| Ask 0.90+, secure (ask 0.96+) | 35 | 22 | 1.0000 | 0.9709 | 0.9446 | | | 0.0010 | 0.0033 |
| Ask 0.90+, not secure | 207 | 30 | 0.8744 | 0.9233 | 0.8977 | −0.0489 (0.0270) | −0.0233 (0.0271) | 0.1126 | 0.1105 |

| Ask band | n | Hits | Hit rate | Mean ask | Mean anchor |
|---|---:|---:|---:|---:|---:|
| below 0.80 | 30 | 19 | 63.3% | 0.749 | 0.731 |
| 0.80–0.90 | 234 | 191 | 81.6% | 0.852 | 0.826 |
| 0.90–0.94 | 144 | 125 | 86.8% | 0.914 | 0.889 |
| 0.94–0.96 | 63 | 56 | 88.9% | 0.944 | 0.918 |
| 0.96+ | 35 | 35 | 100% | 0.971 | 0.945 |

The 96c+ band by date: 7 of 7 (Dec 21), 15 of 15 (Dec 23), 3 of 3 (Dec 25), 10 of 10 (Dec 26). With 35 of 35 the one-sided 95% lower bound is 91.8% if legs were independent; they come from 22 games, so the true bound is lower.

Walk-forward cut. For each test date, the cut is the lowest ask (in 1c steps from 90c) at which earlier protected legs hit at least 93% with at least 20 legs.

| Test date | Training legs | Cut chosen | Test legs at or above cut | Hits | All test legs at 0.90+ |
|---|---:|---:|---:|---:|---|
| Dec 25 | 366 | 0.94 | 8 | 6 | 17 of 20 |
| Dec 26 | 411 | 0.94 | 26 | 24 | 57 of 64 |

The data-chosen cut hit 30 of 34 (88.2%), under 90%. The fixed 96c cut hit 13 of 13 on the same two dates. This is the reason the lint does not learn the cut from four dates.

Within protected legs under 96c the anchor does not separate: anchor 0.90+ hit 93 of 108 (86.1%), anchor below 0.90 hit 88 of 99 (88.9%). The ask rule carries the tier.

The anchor removes about 60% of the protected ask's overstatement (gap −4.2 to −1.6 points). The Brier gain is small (0.1301 to 0.1289) and its standard error was not computed.

No NFL protected leg appears in this panel before today. The 96c rule is NBA evidence.

### 7.5 Structural findings over time

Unique placed contracts by lint block reason:

| Fold | Contracts | Standard YES prop with a protected twin today | Standard YES prop, no twin | NCAAB | Non-core | Not in snapshot | Ask at 1.00 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sep 23 – Oct 31 | 1,436 | 504 | 8 | 0 | 0 | 9 | 0 |
| November | 2,824 | 835 | 24 | 49 | 4 | 0 | 0 |
| Dec 1–14 | 2,000 | 447 | 25 | 495 | 0 | 0 | 0 |
| Dec 15–25 | 3,491 | 572 | 22 | 165 | 0 | 1 | 0 |
| Dec 26 | 465 | 39 | 0 | 0 | 0 | 0 | 3 |

No placed contract was a NO on a YES-only series, and none was a NO on a protected series, so those two checks are guards for the builder rather than fixes for a past fault. The standing rules are recent, so the early rows describe what today's rule would have refused, not errors at the time.

### 7.6 Ticket lint on placed tickets, Dec 21–26

85 tickets, 3,945 ticket legs. The `protected_picks` flag is logged only from Dec 25, so the 39 earlier tickets are all marked `protected_picks_not_confirmed`; that is a logging gap.

| Slate | Tickets | Legs | Protected Picks logged on | Tickets with a blocked leg | Tickets with an unprotected YES prop | Stake | Stake on tickets with a blocked leg | Blocked legs: graded, missed | Other legs: graded, missed |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Dec 21 | 27 | 1,464 | not logged | 9 | 4 | not in these rows | | 98, 12 | 1,360, 210 |
| Dec 22 | 4 | 242 | not logged | 4 | 4 | not in these rows | | 10, 2 | 232, 30 |
| Dec 23 | 8 | 324 | not logged | 8 | 8 | not in these rows | | 35, 12 | 282, 59 |
| Dec 25 | 10 | 412 | 3 | 8 | 8 | $24.46 | $17.29 | 87, 15 | 235, 16 |
| Dec 26 | 36 | 1,503 | 14 | 28 | 20 | $171.68 | $138.66 | 156, 15 | 1,263, 176 |

- Protected Picks: 29 of the 46 tickets on Dec 25–26 were logged with the flag `false` ($16.02 on Dec 25, $101.39 on Dec 26). The standing rule says every Kalshi parlay keeps it on.
- Blocked legs across the five slates: 302 unprotected YES props with a protected twin, 76 NCAAB legs, 11 legs at an ask of 1.00, 4 YES props with no protected series.
- Blocked legs missed 56 of 386 (14.5%); other legs missed 491 of 3,372 (14.6%). No hit-rate effect, as CLA-171 found.
- 83 of 85 tickets had more than one leg in a game and 60 had a same-player pair.
- On the 17 tickets with Protected Picks on, the fill multiple averaged 0.50 of the product of leg odds (range 0.16 to 0.89). A protected ticket pays with one miss, so it should pay less than that product; do not read the ratio as a same-game haircut.
- Five tickets carry a logged `prebet_audit_verdict`; all five say `BLOCK` and all five were placed. The lint gives those five WARN. The ledger does not say whether that verdict was advisory, so this is worth a look by whoever owns the placer.

## 8. Today's shadow rows and the registered forward test

`shadow_legs_20261227.jsonl`: the last tracker quote before 08:13 PT for each of 1,295 legs in 19 games (NBA and NHL standard prop series; the tracker does not follow protected series, totals or spreads). Two quotes were wide; the rest tight.

| Sport, class | Action | Legs | Ask 0.90+ | Secure tier | Booster band |
|---|---|---:|---:|---:|---:|
| NBA standard YES prop | `route_to_prot_twin` | 442 | 113 | 0 (94 have a mid of 0.90+) | 0 |
| NBA NO ceiling | `use` | 744 | 220 | 174 | 486 |
| NHL standard YES prop | `switch_leg` | 3 | 0 | 0 | 0 |
| NHL NO ceiling | `use` | 106 | 35 | 24 | 85 |

- Secure tier: 198 legs across 18 games and 127 players, at most 4 per player. Expected hits 183.6 at `p_leg` (92.7%), 185.6 at the ask.
- Booster band: 571 legs, mean standalone multiplier 1.134.
- Routed YES props: 348 have a mid below 0.90, 71 between 0.90 and 0.935, 23 at 0.935 or more. A protected ask runs about 2.3c above the twin mid (CLA-215), so only the last group is likely to reach 96c.
- A 16-leg shadow pick for the Dabble builder (top `p_leg`, one per player): 16 legs from 9 games, lowest `p_leg` 0.965, product 0.589, 15 NO and 1 YES. It shows the mechanics only; Dabble lines and sides have to be matched before use.

Registered before any of these games start (first tip 12:00 PT):

1. Secure tier, 198 legs: predicted 183.6 hits. Fewer than 174 (87.9%) counts against the tier.
2. Routed YES props with mid 0.90+, 94 legs: predicted 86.7 hits on the standard contract.
3. The ticket in section 6.2: 45 legs, 3 in the secure tier; the lint's naive chance of at most one miss is 1.6%.

Grade them with the post-mortem join once results post.

## 9. Prototype files and tests

Folder: `research/claude_architect/reports/CLA-261_scripts/`.

| File | What it is | Ran? |
|---|---|---|
| `stage_a_registry.jq`, `stage_b_leg_lint.jq`, `stage_c_ticket_lint.jq` | the three programs | yes, pasted inline (`jq -f` is refused) |
| `registry_20261226.jsonl` | 167 registry rows | output |
| `cand_20261227.jsonl`, `shadow_legs_20261227.jsonl` | today's 1,295 candidates and their shadow rows | output |
| `replay_in_placed.jsonl`, `replay_placed.jsonl` | 10,216 placed contracts, linted | output |
| `replay_in_prot.jsonl`, `replay_prot.jsonl` | 817 protected legs, linted | output |
| `tickets_in.jsonl`, `shadow_ticket_legs.jsonl`, `shadow_tickets.jsonl` | 85 tickets: inputs, 3,945 leg rows, 85 ticket rows | output |
| `combo_eligibility.py` | Python port of stages A to C and the outcome join | **not executed** |
| `test_combo_eligibility.py`, `tests/` | `unittest` cases and fixtures with expected rows produced by the jq programs | **not executed** |
| `README.md` | commands and check values | |

Unit-test examples (expected values come from the jq runs):

| Leg | Expected |
|---|---|
| `KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-1` YES, ask 0.86, bid 0.84 | `B_STD_YES`, BLOCK `yes_prop_needs_prot:route_to_twin`, action `route_to_prot_twin`, route `KXNBA3PTPROT-26DEC27ATLSAS-ATLLDORT0-1`, `p_leg` 0.85 from `own_mid`, not secure, `dabble_ok` true |
| `KXNBAPTS-26DEC27MEMLAL-MEMKMURRAY24-15` NO, ask 0.98, bid 0.97 | `C_NO_CEIL`, PASS, `use`, `p_leg` 0.975, `secure90` true, `booster_band` true, `mult_naive` 1.0204 |
| NHL `KXNHLPTS-…` YES | BLOCK `yes_prop_no_prot_series:switch_leg`, action `switch_leg`, no route |
| Protected YES, ask 0.95, no bid | anchor 0.92 from `ask_minus_3c`, `secure90_px` false |
| Protected YES, ask 0.96, no bid | anchor 0.93, `secure90_px` true |
| `KXNBAGAME-…` NO | BLOCK `no_side_on_yes_only_event`, `drop` |
| NCAAB total | BLOCK `ncaab_excluded_on_kalshi`, `kalshi_combo_ok` false, `dabble_ok` true |
| Ticket `D26LATE_BIG_PROT_5` | 45 legs, 25 games, `same_game_extra` 20, `mult_naive` 151.83, `p_at_most_one_miss` 0.0159, WARN |

Fixtures in `tests/` (expected rows were produced by running the jq programs on the fixtures):

| Fixture | Rows | Expected file | Covers |
|---|---:|---|---|
| `fixture_legs.jsonl` | 32 legs | `expected_legs.jsonl` | every block and warn reason, all five anchor sources, the tier boundaries |
| `fixture_ticket.jsonl` | 2 headers + 13 legs | `expected_ticket_legs.jsonl` (stage B), `expected_tickets.jsonl` (stage C) | one clean protected ticket, one ticket that breaks three rules |
| `fixture_outcomes.jsonl` | 6 | used by stage C | outcome join |

Further expected values from those fixtures:

| Fixture leg or ticket | Expected |
|---|---|
| NO ceiling, ask 0.91, bid 0.89 | mid exactly 0.90, `secure90` true (boundary is inclusive) |
| NHL total NO, ask 0.93, bid 0.88 (width 5c) | `tight`, `own_mid` 0.905 |
| NHL total NO, ask 0.93, bid 0.87 (width 6c) | WARN `wide_quote`, anchor 0.90 from `ask_minus_3c`, `secure90_px` true, `secure90` false |
| Spread NO, ask 0.90, bid 0.29 | BLOCK `empty_book`, `drop`, `dabble_ok` false |
| Protected YES, ask 0.96, bid 0.95, twin 0.90 / 0.88 | anchor 0.89 from `twin_mid`, not secure although the ask is 96c |
| Protected series NO, ask 0.94, bid 0.90 | WARN, `route_to_std_twin`, route `KXNBAREB-26DEC27MEMLAL-MEMZEDEY14-12` |
| `KXNFLRECYDS` YES | `route_to_prot_twin`, route `KXNFLRECYDSPROT-…`; `KXNFLPASSATT` YES: `switch_leg` |
| Standard YES prop at ask 1.00 | two block reasons, so the action is `drop`, not a route |
| Ticket `T_CLEAN` (6 legs, 6 games, Protected Picks on) | PASS; `p_all_hit` 0.6930; `p_at_most_one_miss` 0.9557; `mult_naive` 1.36 |
| Ticket `T_BAD` (7 legs, Protected Picks off) | BLOCK with `protected_picks_not_confirmed`, `blocked_legs`, `unprotected_yes_prop`; `same_game_extra` 2; `same_player_pairs` 1; 2 misses of 5 graded, 1 on a blocked leg |

`test_combo_eligibility.py` holds 23 tests in three groups:

| Group | Tests | What they assert |
|---|---:|---|
| Fixture parity | 4 | the port reproduces `expected_legs.jsonl`, `expected_ticket_legs.jsonl`, `expected_tickets.jsonl` and the 167-row registry, row for row, including key order |
| Direct examples | 14 | series parsing, class assignment, both routes, the switch for series with no protected twin, scope blocks, the five anchor sources, tier boundaries, width and empty book, the ask ceiling and late quotes, that the model probability never moves `p_leg`, jq-style rounding, ticket verdicts, the outcome join |
| Data parity | 5 | the port reproduces the four linted files in this folder (1,295, 817, 10,216 and 4,030 rows) and the 85 ticket rows; each skips if a file is missing |

I read the port against the jq programs line by line (reason order, null handling, rounding, key order) and found no difference. That is a reading, not a run.

First step for whoever picks this up: from the scripts folder run `python3 -m unittest test_combo_eligibility -v`. Until that passes, the jq programs are the reference implementation.

## 10. Promotion criteria

| Component | Gate | Evidence needed |
|---|---|---|
| Stages A–C as shadow output | now | none; writes files only |
| Structural BLOCK reasons as hard pre-bet blocks | after the Python tests pass and three slates of shadow rows have been read by hand with no wrong block | these encode standing rules, so no hit-rate bar applies |
| Registry freshness | a snapshot no older than the slate's morning | the Dec 26 snapshot goes stale as series list and delist; MLB returns in 2027 |
| `secure90` as the builder's 90% tier (non-protected legs) | at least 400 secure legs graded after Dec 27, over at least 5 slates and 60 games | hit rate 92% or more; game-clustered one-sided 95% lower bound 90% or more; absolute gap to mean `p_leg` 2 points or less; Brier of `p_leg` no worse than the ask on the same legs |
| Protected YES at 96c+ as a secure floor | at least 100 legs over at least 40 games, NBA and NFL reported separately | at most 5 misses in 100; NFL needs its own 40 legs before the rule applies there |
| Protected YES below 96c | stays outside the secure tier | re-open only if 200 new legs in the 94–96c band hit 93% or more |
| Demotion | two consecutive windows of 200 secure legs under 90% | tier returns to shadow |

With a true hit rate of 93.6% (the replay value), 400 legs pass the 92% bar about nine times in ten if legs were independent; with a true rate of 90% they pass about one time in eleven. Clustering by game widens both.

## 11. Limits

- The registry is one snapshot from Dec 26, 5:00 PM PT. It cannot see a series listed or delisted since, and it says nothing about whether a specific twin market is quoted; the builder must confirm the route ticker exists.
- Protected-leg evidence is NBA, four dates, 34 games. The 96c rule and the 3c haircut are untested on NFL.
- The placed-leg replay has no bids before Dec 25, so `secure90` there is the price-only version.
- All thresholds were set on data that includes the replay dates. The forward test in section 8 is the first out-of-sample check.
- 3,010 of the 3,945 ticket legs have no tip time in the ledger, so the in-play check ran on a quarter of them.
- Ticket probabilities assume independent legs.
- The Protected Picks check reads the ledger's flag; it was not checked against the exchange.
- The secure tier contains no YES leg on today's tracker rows, because the tracker does not quote protected series. A builder that needs protected floors has to supply those quotes.
- Game-event series (`KXNFLOT`, `KXNBARACE`, `KXNHLF10G`, first-touchdown team) pass the lint as usable legs in classes `J_OTHER_YES` and `K_OTHER_NO`, and can carry `secure90`. No placed leg of those classes exists at 90c+, so that flag is unvalidated for them. The builder should treat `secure90` as backed by evidence only for classes A to I until 100 such legs are graded.
- The tier test compares the unrounded anchor with 0.90. An ask of 0.91 with no bid gives an anchor of exactly 0.90 in double arithmetic and passes; the port keeps the same operation order so it agrees. A production version should compare the four-decimal rounded anchor to remove the dependence on floating-point detail.
- The Python port has not been run.

## 12. Reproduction

`CLA-261_scripts/README.md` lists each command, the files it reads and writes, and the check values (registry counts, tier tables, protected bands) to compare against.
