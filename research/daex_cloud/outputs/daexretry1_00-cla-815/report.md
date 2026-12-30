historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-815 — Sport-isolated leg-selection rules for Kalshi protected combos and Dabble 16-leg slips

**Verdict: NO LIVE PROMOTION.** This extends the accepted CLA-781 / CLA-758 / G715 work into implementable, shadow-only rules. On the supplied 85–95¢ data, no sport-local rule reaches the forward bar (`t-stat >= 3` after fees); all train-selected/shadow headline rules are negative after fees or statistically insignificant out of sample, and all four Kalshi payout-multiple ladders are structurally blocked by the 16-leg safety cap. Only **NCAAB** has a train-selectable rule, and NCAAB remains **research-only** under the accepted CLA-781 scope. The NCAAB rule is nominated only for forward **shadow calibration** monitoring; it is not live-eligible. The Dabble 16-leg rule is specified and paper-tested only as a Kalshi proxy; there is no Dabble odds/settlement data in this dataset.

Research only: no bets, orders, RFQs, production edits, daemon restarts, databases, recorder, port 8787, credentials, or git mutations were used.

## 1. Data, provenance, exclusions, and splits

- Full local dataset: `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`
- SHA-256 verified against the required value: `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`
- Raw rows: **50,022**. Dates: **2025-11-03 through 2026-12-26**. Core sports present: NBA, NFL, NHL, NCAAB, NCAAF. **MLB has zero rows**; no soccer, tennis, UFC, or other non-core sports are present.
- Every labelled sport matches the `kalshi_ticker` prefix: **0 mismatches** (NCAAB→KXNCAAMB, NCAAF→KXNCAAF, NBA→KXNBA, NFL→KXNFL, NHL→KXNHL, MLB→KXMLB).
- Rows dated `2026-12-27` or later: **0** (all discarded by rule; historical holdout stops at `2026-12-26`).
- Working base: **47,391** eligible rows after removing 2,620 YES player props missing `*PROT` and 11 one-sided quotes. No cross-sport pooling is used for fitting, selection, calibration, or ranking.

### Excluded / flagged rows

| Check | Rows | Action |
|---|---:|---|
| Non-core sport | 0 | Drop by rule |
| Date after 2026-12-26 | 0 | Drop by rule |
| `kalshi_ticker` / sport mismatch | 0 | Drop by rule |
| YES player props (`player_yes`) | 2,620 | Excluded from production base |
| — missing mandatory `*PROT` suffix | 2,620 | Excluded; all YES props fail (NBA 2,048; NFL 571; NHL 1; train 33, test 538, holdout 2,049) |
| — tickers ending `*PROT` in whole file | 0 | Mandatory gate has zero coverage here |
| One-sided quotes (`bid <= 0` or `ask >= 1` or `bid >= ask`) | 11 | Excluded; action `REQUOTE`, never ranked |
| Ask outside 0.85–0.95 | 0 | — |
| Duplicate full row ids | 0 | — |
| Same date+ticker quoted on both sides | 16 ticker pairs / 32 rows | Flagged; both sides may never appear in one slip |
| MLB rows | 0 | No analysis possible |

**96¢ floor:** `player_yes` requires `ask >= 0.96` in addition to `*PROT`. The supplied file is capped at ask 0.95, so this inherited CLA-781 gate has zero coverage here and is retained unchanged; the rejected 95¢ floor is not restored.

### Split sizes (base-eligible rows)

| Sport | Train `<=2026-09-30` | Test `2026-10-01..2026-11-30` | Historical holdout `2026-12-01..2026-12-26` | Train leg-type coverage |
|---|---:|---:|---:|---|
| NBA | 0 | 4,657 | 6,910 | none |
| NFL | 369 | 4,467 | 503 | `player_no` only; 2 dates / 7 games |
| NHL | 0 | 702 | 1,500 | none |
| NCAAB | 2,004 | 9,636 | 5,829 | `game_team`, `game_total` |
| NCAAF | 523 | 10,291 | 0 | `game_team`, `game_total`; 15 dates |
| MLB | 0 | 0 | 0 | no rows |

This coverage is a hard limitation: NBA and NHL have no train rows; NFL train has only 2 dates / 7 games; NCAAF train has 15 dates; NCAAB train is research-only. No rule is selected across sports, and no sport-local rule is promoted.

## 2. Exact feature definitions and thresholds

All thresholds below are deterministic constants in `analyze.py` and are applied within each sport separately; the selection routine reads train rows only. Exploratory comparisons were run during this research, so the test/holdout numbers are historical validation rather than a pristine preregistration.

| Feature | Exact definition |
|---|---|
| `bid`, `ask` | Dollar prices from the pregame quote; `ask` is entry price. |
| `mid` / `p_leg` | `mid = (bid + ask) / 2`; `p_leg = mid`. Never ask-only or bid-only; never one-sided top price. |
| `width_c` | `round(100 * (ask - bid), 6)` cents. Guard: `width_c <= 5.0`; `width_c > 5.0` is vetoed. |
| `quote_age_min` | `quote_minutes_before_start`. Freshness: **player props `<= 30` minutes; game markets `<= 120` minutes**. `60` minutes is the tight-game ablation. |
| `leg_class` | `game_team`, `game_total`, `player_no`, or `player_yes`. |
| `is_player_prop` | `leg_class in {player_yes, player_no}`. |
| `g715_like` | `is_player_prop and width_c <= 5.0` — operational G715 5c prop-width block. |
| `mid_band` | `85-87` if mid<0.88, `88-89` if <0.90, `90-91` if <0.92, `92-93` if <0.94, else `94-95`. |
| `ladder_tier` | Tier 1 `ask >= 0.90` (safest ceiling rung), tier 2 `>= 0.87`, tier 3 `>= 0.84`, tier 4 `< 0.84`. Larger tier number = tighter/riskier rung; never move down from tier 1 to fill a ticket. |
| Fee | `fee = 0.07 * P * (1 - P)` with `P` in dollars and `0<P<1`. Never `*100`. |
| Leg profit | `profit = outcome_hit - ask - fee` (dollars per $1-payout contract). |
| Ticket profit | $1 plain-dollar stake buys `1 / (P_ticket + fee_ticket)` contracts, where `P_ticket = product(ask_i)` and `fee_ticket = 0.07 * P_ticket * (1 - P_ticket)`; P&L is in dollars. A conservative per-leg summed-fee diagnostic is also computed. |

### Actions: `KEEP` / `REQUOTE` / `DROP`

1. **`DROP` (structural or accepted selection veto):** non-core sport; date > 2026-12-26; ticker/sport mismatch; malformed price; YES player prop missing `*PROT`; YES prop `ask < 0.96`; fresh quote with `width_c > 5`.
2. **`REQUOTE` (never `DROP` solely for this):** stale quote (props >30m; games >120m); `news_flag=True`; one-sided/no two-sided quote (`bid<=0` or `ask>=1` or `bid>=ask`). These legs remain candidates for a fresh quote; a stale news leg is held for requote, not permanently killed.
3. **`KEEP`:** structurally valid, two-sided, fresh, width <=5, and not failing a mandatory gate.

`CLA-781` shadow action maps onto these three actions. `selection_effect` is always `"none_shadow_only"`; `would_order=false` always.

### Sport-local train selection rule

Train only (`date <= 2026-09-30`), per sport, no cross-sport pooling. A variant is selectable only if train `n >= 200`, `dates >= 20`, `games >= 50`, calibration gap `hit - p_leg > 0`, and Brier no worse than the sport's baseline. Rank by highest calibration gap, then lower Brier, then higher net profit.

| Sport | Train-selectable result | Why |
|---|---|---|
| NCAAB | **`L15_w5_fresh_mid90_ceiling`** — width<=5, fresh, `mid>=0.90` | n=789, games=438, dates=114, gap=+0.0194, Brier=0.0530. **Research-only per accepted CLA-781 scope.** |
| NCAAF | None | 523 train rows, only 15 dates (<20 required). Shadow rule uses inherited L06. |
| NFL | None | 369 train rows, 2 dates, 7 games (<50 games/<20 dates). Shadow rule uses L06. |
| NBA | None | 0 train rows. Shadow rule uses L06. |
| NHL | None | 0 train rows. Shadow rule uses L06. |
| MLB | None | 0 rows in dataset. |

`L06_w5_fresh_inherited_G715` (`width<=5` + fresh; inherited G715/CLA-781 guard) is used **only for shadow logging** in sports without a train-selectable rule; it is not train-selected and not approved.

### Accepted CLA-781/CLA-758/G715 decisions preserved

- `p_leg = mid`; rank on the two-sided mid/no-vig anchor, never one-sided top price.
- Keep the 5c prop-width block (and in the implemented candidate rule, width<=5 for all legs).
- Keep mandatory `*PROT` on every YES player prop and the 96¢ floor; do not lower to 95¢.
- Keep stale/news as `REQUOTE`, not `DROP`; no learned walk-forward offsets or learned width cuts.
- NCAAB remains research-only.
- No cross-sport features, models, calibration, rankings, or mixed-sport prototype tickets.
- `protected_picks=True` is mandatory on every Kalshi combo. The outcome model here is plain all-legs-hit; no Protected Picks insurance payout is assumed.
- Dabble slips must be **exactly 16 legs**; dollar stakes only; auto cash-out is locked **OFF**.

## 3. Independence, exposure caps, and replacement rule

### Independence rules (every Kalshi combo / Dabble slip)

- Unique ticker; never both sides of the same ticker (16 flagged ticker pairs / 32 rows).
- One leg per player per slip (all stat families combined).
- Maximum 2 legs per game/event.
- Maximum 1 game-level leg (`game_team` or `game_total` combined) per game.
- One sport and one slate date per prototype slip. Cross-sport mixing is rejected because it would require cross-sport ranking/calibration.
- Same date; no date after 2026-12-26.

### Proposed shadow exposure caps (plain dollars)

| Cap | Dollars |
|---|---:|
| Per ticket | $1.00 |
| Per player | $1.00 |
| Per game/event | $2.00 |
| Per sport | $5.00 |
| Per date | $10.00 |
| Total open stake | $20.00 |

These are proposed shadow caps; they are not historical claim or live authorization. Stakes must be finite positive plain dollars (no units, no NaN/Inf/zero/negative/bool).

### Same-tier replacement when the safer ceiling rung is capped

If a tier-1 player (`ask >= 0.90`) is at its exposure cap, choose a **different player at the same tier, same sport, same date** (`choose_same_tier_replacement`), ranking by highest `p_leg=mid`, then smallest `width_c`, then freshest age, then ticker. If no same-tier different player exists, **refuse the ticket**. Never substitute a tier-2/3/4 (tighter/riskier) rung or lower the width/freshness/price threshold. Worked example is in §7.

## 4. Kalshi protected-combo ladder rules (100x / 250x / 500x / 1000x)

Treat `M` as a target gross payout multiple on a $1-stake all-or-nothing combo. With leg prices `ask_i`, the fair product multiplier is `1 / product(ask_i)`. Minimum legs needed at the cheapest permitted ask (85¢) and at tier-1 ceiling prices:

| Target | Min legs @85¢ | Min legs @90¢ (tier 1 floor) | Min legs @95¢ | 16-leg safe cap | Gate result |
|---|---:|---:|---:|---:|---|
| 100x | 29 | 44 | 90 | 16 | **BLOCKED** |
| 250x | 34 | 53 | 108 | 16 | **BLOCKED** |
| 500x | 39 | 59 | 122 | 16 | **BLOCKED** |
| 1000x | 43 | 66 | 135 | 16 | **BLOCKED** |

**Rule:** `MAX_COMBO_LEGS = 16`. If `min_legs_at_85c > 16`, the ladder target fails closed with `BLOCKED_MIN_..._LEGS_GT_16_LEG_CAP`. Do not relax price floors, add legs, or switch to tighter tiers to reach the target. If a safer ceiling-rung player is capped, switch players at the same tier instead of tightening. This leaves all four named ladders unbuildable under the safe ceiling.

As an upper-bound diagnostic only (explicitly violating the 16-leg cap), I tested synthetic tickets on sport/date days with enough independent legs to reach each target, ranked by `mid`:

| Target stress test | Tickets | Wins | Leg-count range | Mean product-mid probability | Mean $ P&L on $1 stake |
|---|---:|---:|---:|---:|---:|
| 100x | 13 | 0 | 52–85 | 0.0022–0.0060 | -$1.00 |
| 250x | 10 | 0 | 58–99 | 0.0007–0.0023 | -$1.00 |
| 500x | 8 | 0 | 65–108 | 0.0003–0.0011 | -$1.00 |
| 1000x | 4 | 0 | 70–109 | 0.0001–0.0005 | -$1.00 |

**35 long stress tickets, 0 wins, every one -$1.00 on a $1.00 stake.** Together with the prior clean-subset finding (17+ legs 0/77), this kills long ladders rather than nominating them. Actual Kalshi combo quotes and same-game correlation are not observed; product-of-leg-asks is a diagnostic, not a tradeable quote.

## 5. Dabble 16-leg slip rules

1. **Exactly 16 legs.** 15 or 17 legs are rejected by `validate_combo_rules`.
2. Core sports only; one sport and one date per prototype slip; no cross-sport ranking or mixing.
3. Every leg must pass the mandatory gates and width<=5/freshness/requote rules; a YES player prop must carry `*PROT` and meet the 96¢ floor when sourced from the Kalshi protected universe.
4. Rank candidates inside the sport by **two-sided `p_leg = mid` / no-vig anchor descending**; tie-break smaller `width_c`, fresher age, ticker. Never rank by a one-sided top price or ask-only. When both outcome quotes exist in a live two-way market, normalize the two mid-implied probabilities to no-vig; when only the leg's two-sided Kalshi quote exists, use its mid. If the quote is one-sided, mark `REQUOTE`; do not select it.
5. Apply the independence rules (one per player, max 2 per game, max 1 game-level per game, no opposite ticker sides).
6. If fewer than 16 eligible independent legs remain, **do not issue a slip**. Switch to another player at the same tier when possible; never fill with a lower tier or relax the ceiling.
7. Stake is plain dollars ($1.00 shadow ticket); auto cash-out is locked OFF.

### Kalshi-proxy 16-leg diagnostic (not actual Dabble verification)

Ranked by mid anchor, using only the shadow gate `width<=5 + fresh`, one ticket per qualifying sport/date:

| Sport / split | Tickets | All-hit rate | Mean product-mid p | Brier | Net $ P&L per $1 stake | t (date-clustered) |
|---|---:|---:|---:|---:|---:|---:|
| NBA holdout | 6 | 0.333 | 0.401 | 0.225 | -$0.271 | -0.59 |
| NHL holdout | 6 | 0.333 | 0.332 | 0.234 | -$0.121 | -0.22 |
| NCAAB train | 12 | 0.417 | 0.212 | 0.278 | +$0.632 | +1.06 |
| NCAAB test | 25 | 0.440 | 0.355 | 0.256 | -$0.005 | -0.02 |
| NCAAB holdout | 12 | 0.333 | 0.382 | 0.225 | -$0.256 | -0.81 |
| NCAAF train | 5 | 0.200 | 0.326 | 0.173 | -$0.484 | -0.94 |
| NCAAF test | 8 | 0.375 | 0.403 | 0.237 | -$0.180 | -0.45 |

The ask-only comparator was mixed, not better: NCAAB test hit 0.480 / net +$0.066 versus mid 0.440 / -$0.005, but NCAAB holdout ask-only 0.250 / -$0.448 versus mid 0.333 / -$0.256. This is small-sample proxy noise, not evidence against the prior two-sided-anchor rule; there is no Dabble odds/settlement data, so actual Dabble verification remains a forward shadow requirement. No Dabble promotion is possible from this dataset.

## 6. Measured results

### Selected/shadow leg rules — all splits

`SE` columns show **game-clustered / date-clustered** values and the larger value used for t. Profit is net of `0.07*ask*(1-ask)`.

| Sport / rule / split | n (games/dates) | Hit | Mean p=mid | Gap hit-p | Brier | ECE | Net profit | SE gap G/D (max) | t gap | SE profit G/D (max) | t profit |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| NCAAB L15 train | 789 (438/114) | 0.9442 | 0.9248 | +0.0194 | 0.0530 | 0.0194 | +0.0089 | 0.0112/0.0113 (0.0113) | +1.71 | 0.0112/0.0113 (0.0113) | +0.79 |
| NCAAB L15 test | 3,561 (1,038/28) | 0.9219 | 0.9195 | +0.0024 | 0.0720 | 0.0096 | -0.0161 | 0.0054/0.0055 (0.0055) | +0.43 | 0.0054/0.0055 (0.0055) | -2.92 |
| NCAAB L15 holdout | 2,677 (630/17) | 0.9186 | 0.9209 | -0.0023 | 0.0747 | 0.0071 | -0.0174 | 0.0062/0.0053 (0.0062) | -0.37 | 0.0062/0.0054 (0.0062) | -2.80 |
| NCAAF L06 shadow train | 450 (336/15) | 0.9111 | 0.8956 | +0.0155 | 0.0801 | 0.0380 | +0.0018 | 0.0141/0.0182 (0.0182) | +0.86 | 0.0141/0.0178 (0.0178) | +0.10 |
| NCAAF L06 shadow test | 7,736 (775/43) | 0.8842 | 0.8904 | -0.0063 | 0.1013 | 0.0099 | -0.0202 | 0.0066/0.0063 (0.0066) | -0.95 | 0.0066/0.0064 (0.0066) | -3.08 |
| NCAAF L06 shadow holdout | 0 | — | — | — | — | — | — | — | — | — | — |
| NFL L06 shadow train | 362 (6/2) | 0.9144 | 0.9041 | +0.0103 | 0.0776 | 0.0293 | -0.0035 | 0.0218/0.0019 (0.0218) | +0.47 | 0.0214/0.0013 (0.0214) | -0.16 |
| NFL L06 shadow test | 4,434 (63/27) | 0.9026 | 0.9014 | +0.0012 | 0.0871 | 0.0031 | -0.0121 | 0.0080/0.0072 (0.0080) | +0.15 | 0.0080/0.0072 (0.0080) | -1.52 |
| NFL L06 shadow holdout | 465 (36/10) | 0.8989 | 0.8985 | +0.0004 | 0.0895 | 0.0264 | -0.0108 | 0.0220/0.0122 (0.0220) | +0.02 | 0.0220/0.0122 (0.0220) | -0.49 |
| NBA L06 shadow test | 3,802 (203/28) | 0.8924 | 0.8971 | -0.0047 | 0.0954 | 0.0143 | -0.0199 | 0.0091/0.0082 (0.0091) | -0.51 | 0.0091/0.0082 (0.0091) | -2.19 |
| NBA L06 shadow holdout | 6,516 (136/20) | 0.8935 | 0.8936 | -0.0001 | 0.0944 | 0.0082 | -0.0156 | 0.0050/0.0074 (0.0074) | -0.01 | 0.0050/0.0073 (0.0073) | -2.13 |
| NHL L06 shadow test | 552 (182/30) | 0.9022 | 0.8863 | +0.0158 | 0.0875 | 0.0260 | +0.0026 | 0.0128/0.0122 (0.0128) | +1.24 | 0.0128/0.0121 (0.0128) | +0.20 |
| NHL L06 shadow holdout | 1,485 (141/19) | 0.8882 | 0.8890 | -0.0008 | 0.0993 | 0.0241 | -0.0156 | 0.0105/0.0101 (0.0105) | -0.07 | 0.0105/0.0101 (0.0105) | -1.49 |

No selected/shadow rule has positive profit significance; no row reaches `t_profit >= 3`. NCAAB L15 holds calibration out of sample (gaps +0.24¢ test, -0.23¢ holdout; much lower Brier than baseline 0.102 test / 0.095 holdout), but quote EV is negative and significant (`t=-2.92` test, `-2.80` holdout). That is a shadow-calibration nomination only, not a live edge.

### Key ablations (all recorded in `variant_ledger.csv`)

- `L03_width_gt5_veto`: NCAAB train gap +2.89¢ but Brier 0.163 and profit -10.21¢; NCAAF test hit 0.839, profit -7.46¢. Wide quotes are vetoed.
- `L17_stale_only_veto`: NCAAB test gap +9.68¢ on 311 rows, but Brier 0.122 and profit -1.92¢; NCAAF train profit -22.50¢. This supports `REQUOTE`, not pick-stale.
- `L07_w5_fresh_ask90`: NCAAB train positive +0.77¢ profit but test -1.93¢ / holdout -2.21¢; a train-only price floor is not enough.
- `R00_propyes_missing_prot_research`: test n=536, hit 0.9049, p=0.8747, gap +3.01¢, profit +1.66¢; holdout n=1,971, gap +0.98¢, profit -0.68¢. **Excluded** because every row fails mandatory `*PROT` and 96¢; not selectable or promotable.
- Full 468-row ledger includes 18 leg variants × 6 sports × 3 splits, 2 research/must-gate variants × 6 × 3, 2 Dabble proxy variants × 6 × 3, and 4 ladder stress variants × 6 × 3. Every tested variant is recorded.

### Chronological monthly walk-forward (prior dates only)

For each month in 2026-10, 2026-11, 2026-12, variants were reselected using only dates strictly before month start; if prior sport data failed the minimum cluster criteria, the inherited L06 shadow gate was used. NCAAB selected L15; all other sports used L06 fallback. No month uses future outcomes.

| Sport | n (games/dates) | Hit | Mean p=mid | Gap | Brier | Net profit | SE max (profit) | t profit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 10,318 (339/48) | 0.8931 | 0.8949 | -0.0018 | 0.0947 | -0.0172 | 0.0054 | -3.17 |
| NFL | 4,899 (99/37) | 0.9022 | 0.9011 | +0.0011 | 0.0874 | -0.0120 | 0.0075 | -1.60 |
| NHL | 2,037 (323/49) | 0.8920 | 0.8883 | +0.0037 | 0.0961 | -0.0107 | 0.0084 | -1.27 |
| NCAAB | 6,238 (1,668/45) | 0.9205 | 0.9201 | +0.0004 | 0.0732 | -0.0166 | 0.0041 | -4.07 |
| NCAAF | 7,736 (775/43) | 0.8842 | 0.8904 | -0.0063 | 0.1013 | -0.0202 | 0.0066 | -3.08 |
| MLB | 0 | — | — | — | — | — | — | — |

## 7. Worked examples (real rows from the file)

### Action examples

| Case | Date / sport / ticker | Type/side | bid | ask | mid | width | age | Action and reasons |
|---|---|---|---:|---:|---:|---:|---:|---|
| Fresh valid | 2026-11-01 NCAAB `KXNCAAMBSPREAD-26NOV01NDVILL-ND9` | game_team/no | 0.90 | 0.94 | 0.9200 | 4¢ | 30m | **KEEP** — two-sided, fresh, width<=5 |
| Wide quote | 2025-11-03 NCAAB `KXNCAAMBSPREAD-25NOV03BCFAU-BC5` | game_team/no | 0.05 | 0.95 | 0.5000 | 90¢ | 60m | **DROP** — `width_gt_5` |
| Stale quote | 2025-11-07 NCAAB `KXNCAAMBTOTAL-25NOV07OAKPUR-146` | game_total/yes | 0.69 | 0.89 | 0.7900 | 20¢ | 420m | **REQUOTE** — `stale_quote_requote`, not DROP |
| One-sided | 2026-11-07 NCAAF `KXNCAAFSPREAD-26NOV07UWFLUNA-UNA19` | game_team/yes | 0.00 | 0.85 | 0.4250 | 85¢ | 240m | **REQUOTE** — one-sided + stale |
| YES prop gate | 2026-09-27 NFL `KXNFLPASSYDS-26SEP27ARISF-ARIJBRISSETT7-150` | player_yes/yes | 0.86 | 0.87 | 0.8650 | 1¢ | 5m | **DROP** — missing `*PROT` and below 96¢ |

### 16-leg Dabble proxy slip — 2026-11-02 NCAAB (L06 shadow gate, ranked by mid)

All 16 legs are same date/sport, distinct tickers, max two per game, max one game-level leg per game, max one per player, width<=5, fresh; none is one-sided.

| # | Ticker | Class/side | ask | bid | mid | width | age | y |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 1 | `KXNCAAMBGAME-26NOV02MOREWKU-MORE` | game_team/no | 0.95 | 0.94 | 0.94 | 1¢ | 30m | 1 |
| 2 | `KXNCAAMBGAME-26NOV02NAVYGW-GW` | game_team/yes | 0.95 | 0.94 | 0.94 | 1¢ | 30m | 1 |
| 3 | `KXNCAAMBGAME-26NOV02USIBEL-BEL` | game_team/yes | 0.95 | 0.94 | 0.94 | 1¢ | 30m | 1 |
| 4 | `KXNCAAMBGAME-26NOV02ACCOLO-AC` | game_team/no | 0.95 | 0.94 | 0.94 | 1¢ | 60m | 1 |
| 5 | `KXNCAAMBGAME-26NOV02UMBCGMU-UMBC` | game_team/no | 0.95 | 0.94 | 0.94 | 1¢ | 60m | 1 |
| 6 | `KXNCAAMBTOTAL-26NOV02NKUUTEP-128` | game_total/yes | 0.95 | 0.93 | 0.94 | 2¢ | 30m | 1 |
| 7 | `KXNCAAMBTOTAL-26NOV02LIBHP-134` | game_total/yes | 0.95 | 0.93 | 0.94 | 2¢ | 59m | 0 |
| 8 | `KXNCAAMBTOTAL-26NOV02PURGONZ-131` | game_total/yes | 0.94 | 0.93 | 0.94 | 1¢ | 30m | 1 |
| 9 | `KXNCAAMBGAME-26NOV02UNCARICH-UNCA` | game_team/no | 0.94 | 0.93 | 0.94 | 1¢ | 60m | 1 |
| 10 | `KXNCAAMBSPREAD-26NOV02NEBU-BU21` | game_team/no | 0.95 | 0.92 | 0.94 | 3¢ | 60m | 1 |
| 11 | `KXNCAAMBTOTAL-26NOV02MEMISU-134` | game_total/yes | 0.95 | 0.92 | 0.94 | 3¢ | 120m | 1 |
| 12 | `KXNCAAMBSPREAD-26NOV02TNSTMURR-TNST9` | game_team/no | 0.94 | 0.92 | 0.93 | 2¢ | 30m | 1 |
| 13 | `KXNCAAMBTOTAL-26NOV02DARTMRST-163` | game_total/no | 0.94 | 0.92 | 0.93 | 2¢ | 60m | 1 |
| 14 | `KXNCAAMBSPREAD-26NOV02LIPSEMO-LIP20` | game_team/no | 0.95 | 0.91 | 0.93 | 4¢ | 30m | 1 |
| 15 | `KXNCAAMBSPREAD-26NOV02WEBORST-ORST35` | game_team/no | 0.95 | 0.91 | 0.93 | 4¢ | 30m | 0 |
| 16 | `KXNCAAMBTOTAL-26NOV02CMUULM-175` | game_total/no | 0.95 | 0.91 | 0.93 | 4¢ | 30m | 1 |

Product ask = **0.421886**; product mid = **0.354059**; ticket fee (single contract, `0.07*P*(1-P)`) = **0.017073**. Two legs miss, so all-hit `y=0`, $1.00 stake loses **-$1.00**. Product mid was already below product ask (expected quote-EV negative before fee), and all-hit risk compounded the spread/loss. The per-leg summed-fee view is more conservative.

### Same-tier exposure replacement

For NBA 2026-12-03, tier-1 player `MIADMITCHELL2` (`KXNBA3PT-26DEC03WASMIA-MIADMITCHELL2-5`, ask 0.95, mid 0.94) is treated as capped. The replacement at the same tier/sport/date is a different player, `PORDAVDIJA8` (`KXNBA3PT-26DEC03UTAPOR-PORDAVDIJA8-5`, ask 0.95, mid 0.94). No lower tier is allowed; if no same-tier player exists, the ticket is refused.

## 8. Shadow-output schema

JSONL record example for the fresh valid row above (all fields are fixed; `reasons` is a list):

```json
{
  "sport": "NCAAB",
  "date": "2026-11-01",
  "leg": {
    "ticker": "KXNCAAMBSPREAD-26NOV01NDVILL-ND9",
    "side": "no",
    "game": "NCAAB:26NOV01NDVILL",
    "player": "",
    "team": "",
    "stat_family": "Spread",
    "leg_type": "game_team"
  },
  "leg_class": "game_team",
  "ask": 0.94,
  "bid": 0.90,
  "mid": 0.92,
  "width_c": 4.0,
  "p_leg": 0.92,
  "mid_band": "92-93",
  "quote_age_min": 30.0,
  "g715_like": false,
  "cla781_action": "KEEP",
  "reasons": ["ok_two_sided_fresh_width_ok"],
  "selection_effect": "none_shadow_only",
  "would_order": false,
  "fee": 0.003948,
  "y": 1.0,
  "d": 0.056052
}
```

- `y` is the settled `outcome_hit` (0/1; null if unsettled).
- `d` is settled dollar leg profit `y - ask - 0.07*ask*(1-ask)` (null if unsettled).
- `selection_effect` is always `"none_shadow_only"`; `would_order` is always `false`.
- `cla781_action` is one of `KEEP`, `REQUOTE`, `DROP`; every action is shadow-only and cannot call an order path.

## 9. Prototype pseudocode / implementation hooks

The complete stdlib implementation is in `analyze.py`; the core decision is:

```python
def classify(leg, news_flag=False):
    # hard structural / mandatory gates
    if leg.sport not in CORE_SPORTS: return "DROP", ["sport_not_core"]
    if leg.date > "2026-12-26": return "DROP", ["date_after_cutoff"]
    if leg.leg_type == "player_yes" and not leg.ticker.endswith("*PROT"):
        return "DROP", ["yes_prop_missing_prot"]
    if leg.leg_type == "player_yes" and leg.ask < 0.96:
        return "DROP", ["yes_prop_below_96c_floor"]
    # temporary state is REQUOTE, never DROP
    if news_flag: return "REQUOTE", ["news_flag_requote"]
    if leg.age > (30 if leg.leg_type.startswith("player_") else 120):
        return "REQUOTE", ["stale_quote_requote"]
    if not (0 < leg.bid < leg.ask < 1):
        return "REQUOTE", ["one_sided_quote_requote"]
    if 100 * (leg.ask - leg.bid) > 5.0:
        return "DROP", ["width_gt_5"]
    return "KEEP", ["ok_two_sided_fresh_width_ok"]

def ladder_gate(M, max_legs=16):
    # minimum legs possible at 85c; fail closed if above safe cap
    min_legs = ceil(log(M) / log(1 / 0.85))
    return {"allowed": min_legs <= max_legs,
            "reason": "BLOCKED_MIN_%d_LEGS_GT_%d_LEG_CAP" % (min_legs, max_legs)
                      if min_legs > max_legs else "TARGET_REACHABLE"}
```

Additional implemented/validated hooks: `shadow_record`, `independent_pick`, `ticket_metrics`, `validate_combo_rules`, `choose_same_tier_replacement`, `select_on_train`, `compute_metrics` (Brier/ECE/game- and date-clustered SE), `run_walk_forward`, and `simulate_ticket_variants`.

## 10. Forward promotion criteria (preregistered; paper only)

1. **No live use without Blaine's explicit approval.** Historical results only kill or nominate; this report nominates NCAAB L15 for shadow calibration only and does not approve Dabble, ladders, or live execution.
2. Forward evaluation is **shadow/paper only**: log every eligible action with the schema above; no RFQs/orders; plain dollar shadow stake; Protected Picks enabled; `*PROT`+96¢ mandatory on YES props; Dabble exactly 16 legs; auto cash-out locked OFF.
3. Minimum evaluation before any promotion decision, per sport and product: **at least 200 settled legs across at least 20 dates and at least 50 games** for leg calibration, or **at least 100 settled tickets across at least 20 dates** for ticket-level claims. Evaluate only at preregistered checkpoints; no optional stopping.
4. **Calibration gate (priority):** out-of-sample gap `|hit_rate - mean_p_leg| <= 0.01`, ECE <= 0.015, and Brier no worse than the sport baseline. Report both game- and date-clustered SEs and use the larger for inference.
5. **Promotion bar:** `t_profit = mean(net_profit) / max(SE_game, SE_date) >= 3.0` with positive mean net profit after fees, on strictly post-cutoff data, with no variant switching. `t >= 3` is necessary but not sufficient; Blaine's approval is still required.
6. **Ladder gate:** 100x/250x/500x/1000x remain **blocked** while `MAX_COMBO_LEGS=16`; no promotion is possible from leg calibration alone. Any future >16-leg study needs a separate preregistered correlation/fee/exposure protocol and explicit approval.
7. **Dabble gate:** must use actual Dabble quotes, odds, settlement, and 16-leg rules; Kalshi proxy numbers cannot promote Dabble.

## 11. Verified findings vs. hypotheses / limitations

**Verified on this dataset (with the stated exclusions and gates):**
- Hash/scope: 50,022 raw rows; 47,391 base-eligible; 0 sport-ticker mismatches; 0 post-cutoff rows; 2,620 YES props missing mandatory `*PROT`; 11 one-sided quotes; 16 conflicting ticker pairs.
- `p_leg=mid` is close to OOS hit rates after the shadow gate, and Brier/ECE are improved by width<=5 + freshness for NCAAB; however net profit after spread/fee is negative, with no t-profit >= 3.
- Wide (>5c) and stale legs fail profitability/calibration and are rightly vetoed/requoted; stale is not dropped.
- All four 100x–1000x payout ladders require at least 29/34/39/43 legs even at 85¢ (44/53/59/66 at the 90¢ tier-1 floor), above the 16-leg cap; 35 above-cap stress tickets produced 0 wins and -$1 each.
- NCAAB research-only rule L15: calibration gap +0.24¢ test, -0.23¢ holdout; profit -1.61¢ test, -1.74¢ holdout; t -2.92/-2.80. No live promotion.
- No other sport has enough sport-local train clusters for selection; NBA/NHL have zero train rows, NCAAF 15 train dates, NFL 2 train dates/7 games, MLB zero rows.

**Hypotheses / unproven targets / limitations:**
- Protected Picks insurance payout is not in this data; only plain all-legs-hit settlement is measured. The `*PROT`+96¢ gate has zero positive coverage here and is inherited, not re-estimated.
- Actual Kalshi combo quotes, RFQ fills, and same-game/same-sport correlation are unobserved. Product-of-leg-asks, single-ticket fee, and independent-leg assumptions are diagnostics, not executable combo prices; positive correlation would make long tickets worse.
- News flags are not present in the extract; `REQUOTE` on news is an operational rule for live shadow input, not backtested here.
- Dabble odds/settlement are absent; the 16-leg numbers are Kalshi-proxy only.
- No MLB, soccer, tennis, or UFC data exists in the extract; no claim is made for them.
- Small sample clusters (NFL train, NCAAF train, early walk-forward months) make several t-statistics unstable; this is why minimum cluster thresholds and train-only sport-local selection were enforced.
- The proposed dollar exposure caps and replacement behavior are shadow policy proposals awaiting Blaine's approval, not historical measurements.

## 12. Reproduce

Run from `/home/node/Projects/daex-cloud-bundles`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-815/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest outputs/daexretry1_00-cla-815/test_analyze.py -v
```

Deliverables in this folder: `report.md`, `analyze.py`, `test_analyze.py`, `variant_ledger.csv` (468 rows). No `__pycache__`, no database/port/credential access, no orders, no git mutations.
