# CLA-283 — Implementation prototype: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude Architect, Worker 2. Written December 27, 2026, 1:25–2:10 PM PT. Research and shadow output only: no bets were placed, no RFQs were sent, no production code was edited, and no SQLite database was opened. I did not open any result for a game on December 27; the December 27 rows below are pre-tip cards with no outcomes.

**Source topic:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section "D. Picks-site features" (items 9–13): a pick card (model vs market, edge, grade, thesis, risk flags), a fair price with a worst acceptable price, an L5/L10/L20 hit-rate traffic light, a one-tap deep link, and a choice of devig mode.

**Prior validation:** CLA-193 (walk-forward validation of the same heading) found that the lights, the edge grade and the take rule do not improve on the Kalshi mid, and that devig choice matters only for sportsbook prices. This brief turns those verdicts into one card builder that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can all read. It also re-tests the parts that touch leg accuracy on a wider panel, which now includes December 26 and NHL legs.

---

## 1. Verdict

1. **Build the card, but make the Kalshi mid the card probability, and use the five site features as display and audit fields, not as ranking inputs.** On the graded tight-quote tracked legs (Dec 3–26; 15,183 tight cards including the ungraded Dec 27 slate), the mid stays calibrated in every tier, period and class tested. No light, grade or model edge beats it out of sample (§5.1, §5.4, §5.6).
2. **The 6c protected haircut belongs only on a `*PROT` contract's own quote, never on the standard twin's mid.** On standard-contract YES props at 90–96c, the mid is calibrated: Dec 3–16 hit 91.6% against a 92.1% mid (371 legs), Dec 17–25 hit 92.1% against 92.2% (355), Dec 26 hit 91.9% against 92.1% (62). On placed `*PROT` YES legs at 90–96c, the ask minus 1c overstates the hit rate by 6.4 pp (85.6% hit against 92.0%, 180 legs, SE 1.3 pp). After the 6c haircut the gap is −0.4 pp. On the December 26 holdout (69 legs, not used to set the 6c) the haircut card is +2.1 pp against hit, while the raw ask is −3.9 pp. The earlier attempt's v1 cards (`cards_all.jsonl`) applied the haircut to standard mids, which understated those legs by 5.5–5.9 pp. v2 fixes this.
3. **Every `*PROT` YES leg at 96c or above hit: 64 of 64 (31 on Dec 17–25, 33 on Dec 26).** At 90–96c they hit 85.6% and 88.4%. The 96c slot floor for protected YES legs holds forward. Under it, a leg is tier `B_PROT_BAND` and its card probability is ask − 1c − 6c.
4. **The traffic light is display-only.** At mid 90c+, green YES legs hit 91.6%, 94.3% and 86.4% in the three periods (mids 93.1%, 92.9%, 93.0%), while red YES legs hit 90.2%, 93.6% and 91.7%. The sign of the light flips between periods. Picking the top 16 per slate by light found 213 of 219 hits against 211 of 219 by card probability. The paired per-slate differences were +1, +1, +1, −1 and zero on the other 14 slates, so this is noise. On Dabble legs, mixing L10 into the builder probability raises Brier from 0.2378 to 0.2447 (raw L10: 0.2637).
5. **"Worst acceptable price" never says take for a single taker leg at a calibrated mid.** The ask is above the fee-adjusted break-even on all 15,183 tight tracked legs, because the ask is the mid plus half the spread. Show `fair_c` and `max_ask_c` on the card, but put the take decision at combo level, comparing the quoted multiple with `1/∏card_p` (§4.3).
6. **The NO-ceiling veto is a standing order, not a calibration finding.** Tracked NO ceilings at 90c+ are calibrated or slightly cheap: 93.4% against 93.5%, 94.2% against 93.4%, and 95.1% against 93.3% on Dec 26. The card keeps them as `N_NO_CEIL_VETO`: they are visible for display and post-mortems but never eligible for a slot. The v1 cards had made them `A_SLOT` legs, which breaks the "no player NO ceiling traps" order.
7. **Pre-bet audit replay of 224 placed tickets (Dec 1–25):** 61 tickets carried a standard YES prop where a `*PROT` twin was required. 102 carried an NCAAB leg, and 48 more carried a player NO ceiling. Only 13 would have passed all three checks. Leg calibration held at ticket level: 5.79 expected misses per ticket against 5.37 realized. Tickets survived rarely because of leg count (median 35 legs), not because legs were overpriced. On Dec 21–26, 284 placed legs were standard-contract YES props on `*PROT` dates, 232 of them NBA props whose twin exists. The audit should block these.

**Promotion status:** nothing here is ready for live use. Items 2, 3 and 7 are audit and compliance rules that use no fitted model. They are ready for Blaine to review as **shadow** pre-bet checks; §8 gives the bar for each.

---

## 2. Data, scope and execution

| Input | Rows | Content | Use |
|---|---:|---|---|
| `CLA-283_scripts/lit_all.jsonl` | 15,790 | Tracked Kalshi player-prop legs Dec 3–27 (NBA 15,388; NHL 402 on Dec 26–27): ask, bid, production `cal_p`, injury status, result (null on Dec 27), L5/L10/L20 hits at the leg's rung and side from box scores strictly before the game | Card build, calibration, picker |
| `CLA-283_scripts/in_ledger.jsonl` | 8,392 | Placed ticket legs Dec 1–25 from `research/loss_autopsy/legs_all.jsonl`, 224 tickets, NBA 4,982 / NHL 1,815 / NCAAB 1,173 / NFL 422; ask only (no bid) | Placed-leg calibration, ticket audit |
| `CLA-283_scripts/in_placed26.jsonl` | 465 | Placed legs Dec 26 (NBA 328, NFL 67, NHL 57, NCAAF 13), no ticket ids | Holdout |
| `CLA-283_scripts/in_dabble.jsonl` | 419 | Graded Dabble NBA legs Oct 21–Dec 25 with builder probability and L10 at the Dabble line | Dabble check |

These four extracts were left on disk by an earlier attempt at this brief (about 10:00 AM PT). That attempt saved no programs and no report. I spot-checked them against the CLA-193 golden values: 13,215 legs Dec 3–25 in CLA-193 against 12,912 here plus Dec 26–27, the same light rule, and the same box sources. The extracts contain no soccer, tennis or UFC. Sports in scope: NBA, NHL, NFL, NCAAF, NCAAB (NCAAB is audit-only: flagged and never slot-eligible). The panel has no MLB legs because it is the off-season.

**Execution.** `python3` was refused in this runner, as in every Worker 2 session today, so every number here comes from single-line `jq` programs run inline. The Python port and its unit tests were written and desk-checked against those programs but **not executed**. §10 and the scripts README say which is which.

**Walk-forward.** The card has no fitted parameters. Its two constants come from earlier briefs: the 96c protected floor (CLA-210/276) and the 6c protected haircut (CLA-269/277, set on Dec 21–22). So the evaluation is chronological by period: P1 = Dec 3–16, P2 = Dec 17–25, H = Dec 26 (holdout, one slate, no SE). The L5/L10/L20 counts use only games before the leg's game. Every SE is clustered by slate date.

---

## 3. Feature definitions (exact)

For each leg row, `ser` is the ticker's first segment, and `base` is `ser` with a trailing `PROT` removed.

| Field | Definition |
|---|---|
| `prop` | `base` does not end in TOTAL, SPREAD or GAME, **and** (`stat` is non-null **or** `base` ends in PTS, REB, AST, 3PT, PRA, BLK, STL, SOG, GOAL(S), PASSYDS, RSHYDS, RECYDS, REC, PASSTDS, TD, KS, HR, HITS, TB, SAVES). The ledger attaches a `stat` to game totals and moneylines, so the TOTAL/SPREAD/GAME exclusion comes first. Without it, 23 Dec 21–25 game legs were labelled standard YES props |
| `cls` | `PROT_YES` if `ser` ends in PROT; else `STD_YES` for a prop on the YES side; `NO_CEIL` for a prop on the NO side; else `GAME_YES` / `GAME_NO`. Classify on the series suffix, never on `test("PROT")`, which matches the NHL player Protas |
| `width_c` | round(100·(ask − bid)) |
| `quote_state` | `no_quote` (no ask), `ask_only` (no bid), `tight` (width ≤ 5c), `wide` |
| `anchor_p`, `p_src` | tight → (ask + bid)/2, `kalshi_mid`; ask_only → ask − 0.01, `ask_minus_1c`; wide → null |
| `floor_p` | 0.96 for `STD_YES` and `PROT_YES` (protected YES floor); 0.90 otherwise |
| `tier` | `X_NO_ANCHOR` (no anchor); `N_NO_CEIL_VETO` (any `NO_CEIL`); `A_SLOT` (anchor ≥ floor); `B_PROT_BAND` (YES prop, 0.90 ≤ anchor < 0.96); `C_80S` (≥ 0.80); `D_BELOW_80` |
| `card_p` | `anchor_p`, except `PROT_YES` with anchor < 0.96 → anchor − 0.06 |
| `model_p`, `edge_vs_anchor` | production `cal_p`; `cal_p − anchor_p` |
| `grade` | edge ≥ +5 pp A; +2 to +5 B; 0 to +2 C; −2 to 0 D; below −2 F. **Display only**: CLA-193 showed grade A NCAAB legs hit 80.6% against a 94.8% model |
| `fair_c` | round(100·anchor_p) |
| `max_ask_c` | largest integer P in 1–99 with P/100 + 0.07·(P/100)·(1 − P/100) ≤ card_p (the taker break-even after the unrounded Kalshi fee, per CLA-309) |
| `take_ok` | round(100·ask) ≤ `max_ask_c` |
| `light` | null unless L10 and L20 each have 10 or more prior games; **green** if L5 = 5/5 and L10 = 10/10 and L20 ≥ 95%; **red** if L10 ≤ 8 or L5 ≤ 3; else **yellow** (the CLA-193 rule) |
| `prot_required` | `cls` is `STD_YES` or `PROT_YES` |
| `placement_ticker` | for `STD_YES`: `ser + "PROT"` followed by the same suffix (for example `KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-10` → `KXNBAREBPROT-26DEC26CHAATL-ATLDDANIELS5-10`; this pair was checked on Dec 26); otherwise the ticker itself |
| `deep_link` | `https://kalshi.com/markets/` + lowercase placement series; `deep_link_verified: false`. The exact Kalshi web path for a single market was not verifiable here (no web access) |
| `expo_key` | props: `unit|stat` (the player and stat); game legs: game id |
| `slot_eligible` | `tier == A_SLOT` and sport in the core six and not NCAAB. The core-six check was added after the fork's desk-check found a synthetic soccer row could otherwise be eligible. No real input row is outside the core six, so `cards_v2.jsonl` and `cards_ledger.jsonl`, built just before the fix, are unaffected |
| `flags` | `WIDE_QUOTE`, `ASK_ONLY`, `INJ_LISTED` (injury status present and not "Not listed"), `LIGHT_RED`, `PROT_BAND_UNDER_96`, `NO_CEIL_VETO`, `MODEL_GAP_5` (\|edge\| ≥ 5 pp), `ASK_ABOVE_WORST`, `NCAAB_NOT_LIVE`, `OUT_OF_SCOPE` (sport outside the core six) |

**Devig selector (gap item 13).** The card fixes the probability source: `kalshi_mid` for Kalshi legs. For sportsbook-only legs (Dabble builder inputs), CLA-193 measured DraftKings NCAAB favourites at a proportional devig of 0.90 or more: proportional +3.0 pp, additive +1.7, power +0.7, raw +0.2. **Power** is therefore the default for sportsbook legs and **mid** for Kalshi. A user switch could change what the card displays, never `card_p`.

---

## 4. Shadow-output schemas

All feeds are JSONL, one object per line, with `shadow_only: true`. Consumers must ignore unknown fields.

### 4.1 `cla283.pick_card.v2` (one per candidate leg)

```
schema            "cla283.pick_card.v2"
feed              "CLA283-CARDS"
shadow_only       true
venue             "kalshi"
src               "tracked" | "ledger" | "placed26"
slate             "YYYY-MM-DD" (slate date, PT)
sport             "nba"|"nfl"|"nhl"|"ncaab"|"cbb"|"ncaaf"|"mlb"
in_scope          bool    core-6 sport
live_sport_ok     bool    core-6 and not NCAAB
leg               "<ticker>:<side>"
ticker, side, cls, game, unit, stat, thr, tip
ask, bid          float|null
width_c           int|null
quote_state       "tight"|"wide"|"ask_only"|"no_quote"
anchor_p          float|null
p_src             "kalshi_mid"|"ask_minus_1c"|"none"
card_p            float|null     THE leg probability consumers use
model_p           float|null     production cal_p, display
edge_vs_anchor    float|null
grade             "A".."F"|null  display
floor_p           0.90|0.96
tier              "A_SLOT"|"B_PROT_BAND"|"C_80S"|"D_BELOW_80"|"N_NO_CEIL_VETO"|"X_NO_ANCHOR"
slot_eligible     bool
fair_c            int|null
max_ask_c         int|null
take_ok           bool|null
l5, l10, l20      [hits, games]
light             "green"|"yellow"|"red"|null   display
prot_required     bool
placement_ticker  string         *PROT twin for STD_YES
deep_link         string
deep_link_verified false
expo_key          string
ticket_id         string|null    ledger rows only
flags             [string]
result            0|1|null       null for unsettled or forward rows
```

### 4.2 `cla283.slot_pick.v1` (the parlay builder's ordered candidates)

`{schema, slate, leg, placement_ticker, cls, tier, card_p, anchor_p, fair_c, max_ask_c, light, flags, rank}`. Rules (Stage E):

1. Candidates are cards with `slot_eligible` or `tier == B_PROT_BAND`. B legs are listed so the builder can check the live `*PROT` ask: a B leg becomes usable only if the protected twin's own ask is 96c or more.
2. Group by player (`unit`, or `game` for game legs) and sort each group by `card_p`, highest first. The first card in a group is the player's **safest rung**.
3. Walk the groups in order of their safest `card_p`. If the safest rung's `expo_key` is at its exposure cap, **skip the whole player** (`SAFER_RUNG_CAPPED_SWITCH_PLAYER`); never fall through to a tighter rung on the same player. Allow at most 3 legs per game (`GAME_CAP_3`) and at most `max_legs` in total.
4. Rank by `card_p` only. Light, grade and edge never change the order.

### 4.3 `cla283.ticket_audit.v1` (pre-bet and post-mortem)

```
ticket_id, slate, n_legs,
n_std_yes          STD_YES legs (should be placed as *PROT)  -> BLOCK if > 0
n_no_ceil          player NO ceilings                        -> BLOCK if > 0
n_ncaab            NCAAB legs on a live ticket               -> BLOCK if > 0
n_not_slot         legs not A_SLOT                           -> WARN
n_below_80         legs with card_p < 0.80                   -> WARN
n_no_anchor        legs without an anchor                    -> WARN (card_p 0.5 used)
pred_all_hit       product of card_p
exp_misses         sum of (1 - card_p)
fair_multiple      1 / pred_all_hit
quoted_multiple    from the RFQ quote (null in replay)
multiple_ratio     quoted_multiple * pred_all_hit  (>= 1.0 means the quote pays at least fair)
verdict            "3_NCAAB" > "2_STD_YES" > "1_NO_CEIL" > "0_CLEAN" (first failure wins)
```

### 4.4 `cla283.dabble_pick.v1`

`{slate, leg, rank, p_builder, l10, light, flags}`, exactly 16 rows per slip. The builder raises an error if fewer than 16 legs are eligible, instead of shipping a short slip. Rank by builder probability only; the light is shown, never used.

---

## 5. Results

### 5.1 Card calibration by tier and period (tracked legs, tight quotes)

| Tier | Period | n | Slates | Hit | Mean card_p | Gap (SE) | Brier card | Brier model |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A_SLOT | P1 | 27 | 10 | 96.3% | 96.8% | −0.5 (3.9) | 0.0363 | 0.0365 |
| A_SLOT | P2 | 27 | 6 | 100% | 96.6% | +3.4 (0.1) | 0.0012 | 0.0009 |
| A_SLOT | H Dec 26 | 5 | 1 | 100% | 96.4% | +3.6 | — | — |
| B_PROT_BAND (std mid) | P1 | 371 | 11 | 91.6% | 92.1% | −0.5 (1.1) | 0.0764 | 0.0764 |
| B_PROT_BAND (std mid) | P2 | 355 | 6 | 92.1% | 92.2% | −0.1 (0.9) | 0.0733 | 0.0735 |
| B_PROT_BAND (std mid) | H | 62 | 1 | 91.9% | 92.1% | −0.2 | 0.0733 | 0.0731 |
| C_80S | P1 | 1,043 | 11 | 85.7% | 85.1% | +0.7 (1.3) | 0.1207 | 0.1205 |
| C_80S | P2 | 766 | 6 | 84.7% | 85.1% | −0.3 (1.0) | 0.1282 | 0.1284 |
| C_80S | H | 135 | 1 | 81.5% | 84.8% | −3.3 | 0.1524 | 0.1516 |
| D_BELOW_80 | P1 | 1,130 | 11 | 74.6% | 73.5% | +1.1 (1.1) | 0.1877 | 0.1873 |
| D_BELOW_80 | P2 | 778 | 6 | 71.9% | 73.6% | −1.8 (1.6) | 0.2026 | 0.2028 |
| D_BELOW_80 | H | 141 | 1 | 76.6% | 74.6% | +2.0 | 0.1790 | 0.1781 |
| N_NO_CEIL_VETO | P1 | 4,621 | 11 | 83.7% | 83.4% | +0.3 (0.8) | 0.1293 | 0.1291 |
| N_NO_CEIL_VETO | P2 | 3,519 | 6 | 83.5% | 83.0% | +0.6 (0.8) | 0.1278 | 0.1280 |
| N_NO_CEIL_VETO | H | 895 | 1 | 85.0% | 83.0% | +2.0 | 0.1200 | 0.1198 |

The A_SLOT rows for P1, P2 and Dec 26 are the YES 96c+ legs. In my first Stage A run, the NHL rows had a null `stat`, so they were classed as game legs, and Dec 26 A_SLOT held 77 NHL NO player-points legs. The series rule now classes those as `NO_CEIL`; they hit 98.7% against 93.0%. Dec 26 rows are all from the final v2 cards. The P1 and P2 rows are unaffected (no NHL legs before Dec 26). The B rows use v2's `card_p` (the standard mid, no haircut). In v1, with the haircut wrongly applied, the gaps were +5.5, +5.9 and +5.8 pp.

**Reading.** The mid is within about 2 pp of the hit rate in every cell with more than 100 legs. The model's Brier is within 0.0005 of the mid's in every cell, so `model_p` adds nothing and stays a display field (as in CLA-184, CLA-261 and CLA-265).

### 5.2 Class calibration at anchor 90c+ (tracked)

| Class | P1 hit / mid (n) | P2 hit / mid (n) | Dec 26 hit / mid (n) |
|---|---|---|---|
| STD_YES | 92.0 / 92.5 (398) | 92.7 / 92.5 (382) | 92.5 / 92.4 (67) |
| NO_CEIL | 93.4 / 93.5 (1,341) | 94.2 / 93.4 (1,030) | 95.1 / 93.3 (263; NBA 186 at 93.6 / 93.4, NHL 77 at 98.7 / 93.0) |

### 5.3 Protected YES: where the haircut goes (placed legs, unique by ticker, side and date)

| Class | Band | Period | n | Hit | Anchor (ask − 1c) | Anchor gap (SE) | card_p | Card gap |
|---|---|---|---:|---:|---:|---:|---:|---:|
| PROT_YES | 90–96c | Dec 17–25 | 180 | 85.6% | 92.0% | **−6.4 (1.3)** | 86.0% | −0.4 |
| PROT_YES | 90–96c | Dec 26 (holdout) | 69 | 88.4% | 92.3% | −3.9 | 86.3% | +2.1 |
| PROT_YES | 96c+ | Dec 17–25 | 31 | 100% | 97.0% | +3.0 | 97.0% | +3.0 |
| PROT_YES | 96c+ | Dec 26 | 33 | 100% | 97.3% | +2.7 | 97.3% | +2.7 |
| STD_YES (placed) | 90–96c | Dec 1–16 | 136 | 89.7% | 91.5% | −1.8 (2.8) | 91.5% | −1.8 |
| STD_YES (placed) | 90–96c | Dec 17–25 | 99 | 95.0% | 91.6% | +3.3 (0.6) | 91.6% | +3.3 |
| NO_CEIL (placed) | 90–96c | Dec 1–16 | 452 | 93.8% | 91.6% | +2.2 (1.1) | — | — |
| NO_CEIL (placed) | 90–96c | Dec 17–25 | 418 | 92.8% | 92.1% | +0.8 (1.4) | — | — |

The same events priced on the standard contract are calibrated. The protected contract's ask runs about 6c rich below 96c, and the gap is gone at 96c and above. So the haircut belongs on the `*PROT` quote, and the 96c protected floor is right. For a binomial at 64 legs and p = 0.97, P(64 of 64) = 0.142, so 64 of 64 is consistent with the asks rather than evidence that they are too low.

### 5.4 Traffic light at anchor 90c+ (tracked)

| Side | Light | P1 hit / mid (n) | P2 hit / mid (n) | Dec 26 hit / mid (n) |
|---|---|---|---|---|
| YES | green | 91.6 / 93.1 (131) | 94.3 / 92.9 (158) | 86.4 / 93.0 (22) |
| YES | yellow | 93.3 / 92.4 (193) | 91.2 / 92.4 (159) | 96.3 / 92.0 (27) |
| YES | red | 90.2 / 91.4 (61) | 93.6 / 92.0 (62) | 91.7 / 92.1 (12) |
| NO | green | 95.4 / 94.2 (497) | 94.7 / 94.0 (435) | 90.9 / 94.1 (66) |
| NO | yellow | 92.8 / 93.2 (584) | 94.2 / 93.1 (451) | 95.7 / 93.1 (70) |
| NO | red | 91.2 / 92.4 (216) | 92.7 / 92.7 (137) | 100 / 92.7 (26) |

No light colour keeps the same sign across all three periods, and no P1 or P2 deviation reaches 1 SE (largest 0.94). Dec 26 also has 101 NO and 6 YES legs with no light, mostly NHL, where no box history was joined. On Dec 26, green did worst on both sides. This repeats CLA-193's walk-forward result (17 of 18 feature rows worse than the bare mid). The light stays on the card for display and stays out of `card_p` and the ranking.

### 5.5 Fair and worst acceptable price

`take_ok` was false on all 15,183 tight tracked legs. That is the expected arithmetic: with a calibrated mid, the ask equals the mid plus w/2, the fee is positive, and so the ask is always above break-even for a single taker leg. The display is still useful. `fair_c` against the ask shows the cost of crossing the spread, and `max_ask_c` is the price at which a resting maker order would break even. The decision belongs at combo level. CLA-311 found that combos under 25x fill at roughly the product of the asks, so `multiple_ratio = quoted_multiple × ∏card_p` is the field that measures combo multiplier efficiency. The replay ledger has no quoted multiples, so `multiple_ratio` is null there.

### 5.6 Top 16 per slate (Dabble-style accuracy on tracked Kalshi legs; one per player, 3 per game)

| Ranking key | Legs | Hits | Expected (Σ card_p) |
|---|---:|---:|---:|
| card_p (mid), then model | 219 | 211 | 212.6 |
| light, then card_p | 219 | 213 | 211.6 |
| model_p, then card_p | 219 | 210 | 212.3 |
| card_p, YES legs only | 219 | 206 | 207.5 |

There are 18 slates, and many have fewer than 16 eligible legs under the one-per-player and three-per-game rules. The light minus card_p difference by slate was +1 on 3 slates, −1 on 1 and 0 on 14 (sign test p = 0.63). Every ranking is within 2 hits of its own expectation. Here, too, the mid is the probability and the order.

### 5.7 Dabble legs (graded NBA, Oct 21–Dec 25, builder probability present: 380 legs, 372 in 16-leg slips)

| Measure | Value |
|---|---|
| Hit / mean builder p | 60.8% / 63.2% (builder 2.4 pp high) |
| Builder p 70%+ | 66.7% hit against 74.5% (42 legs) |
| Builder p 60–70% | 61.3% against 64.9% (217) |
| Builder p under 60% | 57.9% against 56.4% (121) |
| By month: Oct / Nov / Dec | 58.0 vs 62.1 / 56.8 vs 66.7 / 66.0 vs 61.6 |
| Brier on 299 legs with L10 ≥ 5 games: builder / (h10 + 5·p)/(n10 + 5) / half blend / raw L10 | **0.2380** / 0.2469 / 0.2447 / 0.2637 |

The light makes Dabble legs worse in every blend tried. The real Dabble problem is the builder's overconfidence at 70%+ (CLA-088 and CLA-111 cover it). The Dabble card therefore shows the light, ranks by builder probability, and always returns exactly 16 legs.

### 5.8 Pre-bet audit replay: 224 placed tickets, Dec 1–25

| Verdict (first failure) | Tickets | Mean legs | All legs hit | At most one miss | Σ pred_all_hit | Mean misses |
|---|---:|---:|---:|---:|---:|---:|
| 0_CLEAN | 13 | 31.5 | 0 | 1 | 0.05 | 4.92 |
| 1_NO_CEIL | 48 | 41.9 | 0 | 9 | 1.29 | 4.94 |
| 2_STD_YES | 61 | 36.8 | 1 | 8 | 2.04 | 4.84 |
| 3_NCAAB | 102 | 36.6 | 0 | 4 | 2.17 | 5.95 |
| **All** | **224** | median 35 (2–150) | **1** | **22** | **5.54** | **5.37** |

| Split | Tickets | Expected misses Σ(1 − card_p) | Realized misses |
|---|---:|---:|---:|
| All | 224 | 5.79 | 5.37 |
| No leg under 80c | 92 | 5.73 | 4.74 |
| Dec 1–16 | 129 | 5.25 | 5.16 |
| Dec 17–25 | 95 | 6.53 | 5.65 |

Tickets with any leg under 80c: 0 of 132 hit every leg and 4 had at most one miss. Tickets with none: 1 of 92 hit every leg and 18 had at most one miss.

**Reading.** On average the legs were not overpriced: realized misses ran 0.4 per ticket *below* the card expectation. The summed all-hit expectation of 5.54 against 1 realized comes from a few short tickets carrying most of the predicted mass, plus misses clustering within tickets (CLA-104, CLA-087). This audit cannot tell those two apart. The levers are leg count and the 80c floor, not a better leg probability. NCAAB tickets averaged 5.95 misses against 4.8–4.9 for the others. That is consistent with the existing NCAAB exclusion, though NCAAB legs also came with longer tickets on the same days.

### 5.9 Protected-pick compliance on the protected dates

| Date | Placed legs | `*PROT` YES | Standard YES props (NBA) | Unique standard tickers | NO ceilings | NCAAB |
|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | 1,458 | 692 | 22 (22) | 11 | 529 | 76 |
| Dec 22 | 242 | 63 | 10 (8) | 4 | 149 | 0 |
| Dec 23 | 929 | 258 | 75 (75) | 67 | 480 | 0 |
| Dec 25 | 843 | 218 | 138 (97) | 60 | 412 | 0 |
| Dec 26 | 465 | 225 | 39 (30) | 39 | 126 | 0 |

On every date since protected placements began, standard YES prop contracts went onto tickets: 284 legs, 232 of them NBA props whose `*PROT` twin exists (checked by ticker suffix on Dec 26). Some may be rungs without a listed twin, which this replay cannot see. The audit's `n_std_yes` check would have caught each one before placement. Player NO ceilings made up 1,570 of the 3,472 Dec 21–25 ledger legs (45%), against the standing order.

---

## 6. December 27 forward shadow (pre-tip cards only; no results opened)

`cards_dec27_shadow.jsonl` holds 1,310 cards: A_SLOT 5, B_PROT_BAND 88, C_80S 178, D_BELOW_80 177, N_NO_CEIL_VETO 860, X_NO_ANCHOR 2. `picks_dec27_shadow.jsonl` holds the 16 Stage E candidates (5 A_SLOT plus the 11 best B legs, one per player, at most 3 per game, empty cap table). Their product of `card_p` is 0.452. The first five:

| Rank | Placement ticker | Tier | card_p | fair / max ask | Light |
|---:|---|---|---:|---|---|
| 1 | KXNBAASTPROT-26DEC27PORDET-PORJMORANT1-2 | A_SLOT | 0.965 | 97 / 96 | red |
| 2 | KXNBAASTPROT-26DEC27ATLSAS-SASDHARPER2-2 | A_SLOT | 0.965 | 97 / 96 | yellow |
| 3 | KXNBAASTPROT-26DEC27MINGSW-GSWDGREEN23-2 | A_SLOT | 0.965 | 97 / 96 | yellow |
| 4 | KXNBAREBPROT-26DEC27PHILAC-LACBMILLER18-2 | A_SLOT | 0.960 | 96 / 95 | yellow |
| 5 | KXNBAREBPROT-26DEC27PHILAC-PHIVEDGECOMBE77-2 | B_PROT_BAND | 0.955 | 96 / 95 | yellow |

These are research output under the December 27 research-only override. They are not tickets and nothing was placed. Grading these 16 legs and the 1,310 cards after settlement is the first forward check (§8). Only 5 legs on a 1,310-card slate clear the protected 96c floor on the standard mid, so a strict A-only builder would rarely fill a large rung. That is a real cost of the floor, and Blaine should see it before any promotion.

---

## 7. Pseudocode

```
build_card(row):
    ser  = row.ticker.split("-")[0];  base = ser without trailing "PROT"
    prop = not base.endswith(TOTAL|SPREAD|GAME) and (row.stat or base.endswith(PROP_SUFFIXES))
    cls  = PROT_YES if ser.endswith("PROT") else STD_YES if prop and yes else NO_CEIL if prop else GAME_<SIDE>
    quote_state, anchor = tight->mid | ask_only->ask-0.01 | wide->None
    floor = 0.96 if cls in (STD_YES, PROT_YES) else 0.90
    tier  = X if anchor is None else N if cls==NO_CEIL else A if anchor>=floor
            else B if yes-prop and anchor>=0.90 else C if anchor>=0.80 else D
    card_p = anchor - 0.06 if cls==PROT_YES and anchor<0.96 else anchor
    max_ask_c = max P in 1..99 with P/100 + 0.07*(P/100)*(1-P/100) <= card_p
    placement = ser+"PROT"+suffix if cls==STD_YES else ticker
    light, grade, flags as in section 3
    return card

select_slots(cards, caps, max_legs=16, game_cap=3):
    groups = group cards where slot_eligible or tier==B by player; sort each by card_p desc
    for g in groups sorted by g[0].card_p desc:
        safe = g[0]
        if len(picks)==max_legs: break
        if caps.get(safe.expo_key): skip player (never take g[1:])
        elif per_game[safe.game] >= game_cap: skip
        else picks.append(safe)
    return picks ranked 1..n

audit_ticket(cards):
    counts -> verdict (NCAAB > STD_YES > NO_CEIL > CLEAN); pred=prod(card_p or 0.5); exp_misses=sum(1-card_p)

dabble_rank(legs): sort by p_builder desc, one per player; raise if fewer than 16; return exactly 16
```

The full standard-library port is `CLA-283_scripts/cla283_picks_site_features.py`. Its tests are in `test_cla283_picks_site_features.py`. Both were written to match the jq stages and neither has been run (§10).

---

## 8. Promotion criteria (nothing is promoted by this report)

All require Blaine's explicit yes. Each tested version goes in the multiple-testing ledger (§9).

| Item | Shadow now | Bar for promotion |
|---|---|---|
| Card feed `pick_card.v2` as the leg probability source (mid for Kalshi) | Yes | Already the house finding (CLA-184/261/265/273). Before live use: Python port tests pass, parity with jq on every fixture, and 3 forward slates graded with \|gap\| < 2 pp at 90c+ |
| `*PROT` haircut on the protected quote only (6c under 96c) | Yes | Forward t ≥ 3.0 on `*PROT` YES 90–96c legs placed **after** Dec 26 that the raw ask is overpriced, with the haircut card within 2 pp. About 150 new legs at the current 4–6 pp gap |
| 96c protected slot floor | Yes | Already supported (64 of 64 at 96c+). Keep. Show the fill-rate cost (5 of 1,310 on Dec 27) |
| Audit BLOCK checks: standard YES where `*PROT` is required, NO ceilings, NCAAB | Yes | Compliance rules, not models, so no t-stat applies. Blaine's yes to wire them as hard pre-bet blocks |
| Switch-player rule in `select_slots` | Yes | Compliance rule. Unit test plus one live-shaped dry run (`fast_parlay_placer.py --dry-run`) with a cap table |
| Light, grade, edge, take rule | Display only | Not eligible for ranking or `card_p` unless a forward t ≥ 3.0 appears on an untouched holdout. CLA-193 and this report both found none |
| Dabble light blend | Rejected | — |

Holdout: the December 27 slate onward stays untouched until it is graded once for this brief's forward check.

---

## 9. Multiple-testing ledger entries (this brief)

17 versions were examined: tier rule ×1; haircut placement ×2 (standard mid against `*PROT` quote only); light colour × side ×6; top-16 ranking keys ×4; Dabble blends ×3; ticket verdict ×1. None was promoted. The only result above |t| = 3 is the `*PROT` 90–96c ask overstatement (−6.4 pp, SE 1.3, t ≈ 4.9 on Dec 17–25). It replicates an earlier finding (CLA-269/277) rather than finding a new edge, and it was not re-fit here.

---

## 10. Files (`research/claude_architect/reports/CLA-283_scripts/`)

| File | Rows | Status |
|---|---:|---|
| `lit_all.jsonl`, `in_ledger.jsonl`, `in_placed26.jsonl`, `in_dabble.jsonl` | 15,790 / 8,392 / 465 / 419 | Inputs left by the earlier attempt; reused |
| `cards_all.jsonl` | 15,790 | **Superseded v1** (NO ceilings as slots, haircut on standard mids). Do not use |
| `cards_v2.jsonl` | 15,790 | Stage A output, tracked legs. Executed (jq) |
| `cards_ledger.jsonl` | 8,857 | Stage A output, placed legs (fixed prop rule). Executed (jq) |
| `cards_dec27_shadow.jsonl`, `picks_dec27_shadow.jsonl` | 1,310 / 16 | Forward shadow output. Executed (jq) |
| `stage_*.jq` | | The exact single-line programs behind every table (saved by the fork; paste inline, because `jq -f` is refused) |
| `fixtures_in.jsonl`, `fixtures_expected.jsonl`, `fixtures_picker.json` | 31 / 31 / 9 cards | Fixture inputs and jq-computed expected outputs, covering every tier, class and flag, a game leg that carries a `stat`, a `*PROT` leg under 96c, and a synthetic soccer row. The final `stage_a_cards.jq` reproduces all 31 expected rows exactly (re-run at the end of the session). The picker fixture checks the switch-player and 3-per-game rules |
| `cla283_picks_site_features.py`, `test_cla283_picks_site_features.py` | | Python port and unit tests. **Not executed**: `python3` was refused. First command: `python3 -m unittest test_cla283_picks_site_features -v` from the scripts folder |
| `README.md` | | Commands, golden values, run status |

**Integration points, all shadow:** the parlay builder reads `slot_pick.v1` and uses `placement_ticker`, so `*PROT` is automatic. The pre-bet audit reads `ticket_audit.v1` before `fast_parlay_placer.py --live` (a proposed hook, not wired). The Dabble builder reads `dabble_pick.v1`. The post-mortem joins `pick_card.v2` on `leg` with settled results. The command-center site can render `fair_c`, `max_ask_c`, `light`, `grade`, `flags` and `deep_link` per leg, but today's payload is ticket-level only (`scripts/push_command_center.py`, per CLA-193). Adding a leg-level card list to it would be a production change and needs Blaine's approval.
