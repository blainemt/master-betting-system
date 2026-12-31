historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-819 — Leg-selection rules for Kalshi protected-combo ladders and Dabble 16-leg slips (pass 3)

**Verdict: NO LIVE PROMOTION.** This pass extends CLA-789's `cla749.leg_rules.v2` walk-forward result into an implementable `cla819` rule set for Kalshi 100x/250x/500x/1000x ladders and Dabble 16-leg slips, with exact inclusion gates, vetoes, independence, dollar exposure caps, worked examples, a shadow schema, and forward promotion criteria. The CLA-789 findings are taken as prior settled evidence; new public-data validation is reported separately. No rule reaches the `t >= 3` forward bar in either source. K7 remains a CLA-789 promote-candidate only; K3 remains high-priority shadow; K9 v2 and all probability offsets are rejected as accuracy rules; K14/middle/K7b/B3 are exposure or variance controls only. Every Kalshi ladder in the public 85–95¢ test fails the accuracy-first cap gate, and no Dabble proxy is promoted.

Research/spec/prototype only: no bets, orders, RFQs, production edits, daemon restarts, database/WAL/SHM access, recorder/port 8787 access, credential reads, or git mutations. Core six sports only; sports are processed separately and never pooled for features, calibration, selection, or ranking. MLB has zero rows in the public file and is marked unavailable, not negative.

## 1. Evidence, source availability, and data used

**Prior settled evidence (embedded CLA-789 report; not recomputed here).** The CLA-789 pass had:
- 8,072 unique graded placed legs with ask; 347 placed tickets; 32,100 tracker legs with two-sided mid; 796 placed *PROT YES legs with quote width; 654 Dabble legs; all outcomes on or before Dec 26, 2026; Dec 27+ sealed.
- K7 (one leg per player, keep max-mid rung) on 90%+ legs: dropped `d = -2.4pp` vs kept `+0.6pp`, gap `+3.0pp` (SE 1.3, t 2.3, n 891/1,640); positive in 5/5 test weeks from Nov 23 but negative in the prior three weeks (`-6.7, -1.2, -4.6pp`); NBA-only (`-2.7` vs `+0.5pp` at 90%+), NFL null, NHL wrong sign (n 21).
- K3 *PROT YES at 96¢+: **98/98**, mean ask 0.975, exact 95% lower bound 0.970; 10/10 wider than 2¢; 90–96¢ was 240/280 = 0.857 vs 0.923 ask (−6.6pp), width did not rescue it (≤2¢ 0.859 vs >2¢ 0.849).
- K9 v2 dropped NHL PTS/AST NO legs beat their ask (+2.4pp vs −0.1pp; wrong sign in 4/5 weeks): **reject as accuracy**.
- K14 tail-total NO sign flips by sport (NBA dropped lower strikes 0.929 vs 0.844 ask; NHL/NCAAB dropped worse; learned offset ΔBrier +0.00138, t 4.1 against): exposure only, no probability term.
- Middle veto −2.9 vs +0.3pp, 4/7 week sign flips, sequential filter −5.4pp: research shadow only.
- K7b/mixed adds nothing beyond K7; B3 per-game cap has no accuracy support (4+ legs/game calibrated +0.1pp vs ≤3 −6.5pp); Dabble overall no-vig overstates by −5 to −6pp.
- Ticket replication: clean tickets won 4 vs 8.8 expected; violating tickets 0 vs 1.5; violating excess misses +2.2pp/leg (SE 0.4, n 126) vs clean +1.0pp (SE 0.4, n 221). At 45 legs the 1.2pp gap cuts P(win) to ~0.55×.
- No offset beats Brier; nothing reached t ≥ 3. K7 is the only promote-candidate (NBA-scoped); K3 shadow; all else exposure/compliance.

**New public-data validation.** The named derived exports (`research/claude_handoff/real_tickets_export.csv`, `real_ticket_legs_export.csv`) and CLA-789 JSONL scripts were not present in this checkout; I did not access databases/network to reconstruct them. I reused the previously verified local public file `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`, SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`. It contains 50,022 raw rows; 47,391 base-eligible rows after mandatory gates; dates 2025-11-03 through 2026-12-26; sports NBA, NFL, NHL, NCAAB, NCAAF; **MLB has zero rows**. No row dated 2026-12-27 or later, 0 non-core sports, 0 ticker/sport mismatches.

### Exclusions and split coverage

| Check | Rows | Handling |
|---|---:|---|
| Non-core sport | 0 | Drop |
| Date > 2026-12-26 | 0 | Drop |
| Ticker/labelled-sport mismatch | 0 | Drop |
| YES props (`player_yes`) | 2,620 | Excluded from production base |
| — missing mandatory `*PROT` | 2,620 | All fail (NBA 2,048; NFL 571; NHL 1; train 33/test 538/holdout 2,049) |
| Tickers ending `*PROT` | 0 | K3 96¢ floor has zero positive coverage here |
| One-sided quotes | 11 | `REQUOTE`, never ranked |
| Ask outside 0.85–0.95 | 0 | — |
| Same date+ticker both sides | 16 pairs / 32 rows | Flagged; never co-selectable |
| Duplicate full ids | 0 | — |

Base counts by sport/split (train/test/holdout): NBA 0/4,657/6,910; NFL 369/4,467/503; NHL 0/702/1,500; NCAAB 2,004/9,636/5,829; NCAAF 523/10,291/0; MLB 0/0/0. Train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. NBA/NHL have no train rows; NFL train is 2 dates/7 games of `player_no`; NCAAF train has 15 dates; NCAAB is research-only. Train-only sport-local selection: only **NCAAB M90_ALL** passed the minimum cluster filter (n=796, games=445, dates=115); all other sports **NONE**.

## 2. Exact feature definitions and rule set (`cla819.leg_rules.v3`)

All features are computed at decision time from the pregame quote and stored before settlement:

| Feature | Definition / threshold |
|---|---|
| `p_leg` | `mid = (bid + ask) / 2`; never one-sided top price; `ask` is entry. |
| `ask`, `bid` | Dollar prices; `fee = 0.07*P*(1-P)` in dollars; `profit = outcome_hit - ask - fee`; never `*100`. |
| `width_c` | `round(100 * (ask - bid), 6)` cents. |
| `quote_age_min` | `quote_minutes_before_start`; must be `> 0` (pregame); freshness audit: props `<= 30m`, game markets `<= 120m`; stale -> `REQUOTE`, not permanent DROP. |
| `series` | ticker token before first `-` (e.g., `KXNBAPTS`, `KXNBATOTAL`, `KXNCAAFSPREAD`). |
| `player`, `game`, `team` | From the labelled row; player is required for player props. |
| `k7_keep` | Among all legs for the same `player` in `(sport,date,game)`, keep the maximum `mid`; ties by `kalshi_ticker` ascending then `side` ascending. One leg per player; dropped rung is `k7_dropped`. |
| `k7b` | Mixed YES/NO for one player/entity; folded into K7 (one leg per player makes mixed impossible). |
| `k14_keep` | Among non-player legs sharing `(sport,date,game,series)`, keep maximum `mid`; ties by ticker/side. Dropped lower strikes are `k14_dropped`. |
| `k9_keep` | NHL PTS/AST NO: rank by `ask` descending within `(date,game,team)`, keep ranks 1–3. **Exposure ledger tag only; not a selection rule.** |
| `middle` | Game contains both a full-game Spread NO and a full-game Total YES; both legs flagged. Research shadow only. |
| `is_floor` | `player_yes` with ticker ending `*PROT` and `ask >= 0.96`. No width cap and no mid-floor applied to floor legs. |
| `k3_pass` | Not a YES player prop, or `is_floor` (mandatory `*PROT` + ask >= 0.96). All YES props missing `*PROT` drop; all `*PROT` YES under 96¢ drop. |
| `is_booster` | `game_total` side NO (tail-total NO) or `game_team` Spread side NO (extreme spread NO). |
| `right_tail_breakout` | YES player prop with mandatory `*PROT` and ask >= 0.96; admitted only through the K3 floor, never as a separate probability override. Public coverage is zero. |
| `clean_v3` | `k3_pass` and (`is_floor` or (`mid >= 0.90` and `width_c <= 5`)) and `k7_keep` and `k14_keep`; pregame/two-sided/ticker/core filters and freshness are checked at audit. |
| `ordinary` | Non-floor leg with `mid >= 0.90` and `width_c <= 5.0`. |
| `ladder_n_min(M)` | `ceil(log(M) / log(1/0.90))` = 44 / 53 / 59 / 66 for 100x / 250x / 500x / 1000x. |
| `ladder_n_cap(M)` | `ceil(1.15 * ladder_n_min(M))` = 51 / 61 / 68 / 76. |

### Inclusion thresholds, vetoes, and actions

**Ordinary Kalshi leg (ladders and combos):** core-6 sport; date `<= 2026-12-26`; ticker/sport match; pregame two-sided quote; fresh; `k3_pass`; either `is_floor` or (`mid >= 0.90`, `width_c <= 5`); `k7_keep`; `k14_keep`. Any `player_yes` without `*PROT`, or with ask `< 0.96`, is a hard **DROP**. One-sided or stale quote is **REQUOTE**, never ranked. Non-floor below-90% mid, width >5¢, K7-dropped, or K14-dropped is **EXCLUDE** (filter, not a market verdict). Middle is a shadow flag only (do not hard-block on the present evidence).

**Vetoes (hard/selection):**
- V1: non-core sport, date after cutoff, ticker/sport mismatch, malformed quote.
- V2: YES player prop missing `*PROT` or ask `<0.96` (standing rule; no 90–96¢ protected floor).
- V3: K7/K14 duplicate within a ticket; one leg per player/game and one per game/series.
- V4: `mid < 0.90` or `width_c > 5` for non-floor legs.
- V5: measurement/audit gates: duplicate ticker, >2 legs/game, >1 game-level leg/game, >2 boosters/slip, cross-sport/date mixing, invalid stake, auto cash-out not locked OFF.
- K9 v2 is **not** a veto; middle veto is **not** a live veto (research shadow); no correlation credit (K15 rejected); no rule-specific probability offset.

**Exposure caps (plain dollars, shadow defaults; require Blaine's approval for any production use):**

| Cap | Dollars |
|---|---:|
| Per ticket (ladder tier or Dabble slip) | $1.00 |
| Per player | $1.00 |
| Per game/event | $2.00 |
| Per sport | $10.00 |
| Per slate | $20.00 |
| Total open stake | $50.00 |

Stakes must be finite positive plain dollars (reject NaN/Inf/zero/negative/bool). **If a safer ceiling rung is at its cap:** switch to a different player at the **same tier** (`choose_same_tier_replacement`); if none exists, refuse the ticket. Never drop to a lower/tighter tier. Tiers: 1 = `*PROT YES` floor (`ask >= 0.96`), 2 = ordinary `mid >= 0.93`, 3 = ordinary `mid 0.90–0.93`, 4 = research only.

**Independence:** one leg per player; max 2 legs per game (full prototype tickets); max 1 game-level leg (`game_team`/`game_total`) per game; one non-player leg per `(game,series)`; boosters <=2 per slip and on distinct games; unique ticker; never both sides same ticker; same sport/date per prototype slip; no cross-sport ranking or calibration. No correlation credit.

### Kalshi ladder rules (100x / 250x / 500x / 1000x)

A ladder rung is a **single-sport, single-date clean leg pool** built from `clean_v3`, ranked accuracy-first: floor legs first, then descending `p_leg = mid`, then smaller width, fresher age, ticker. Select the shortest prefix within `[N_min, N_cap]` whose product of **asks** satisfies `1 / product(ask) >= target`. If the top prefix at `N_cap` does not reach the target, **fail closed** (`MULTIPLIER_BELOW_TARGET`): do not add legs beyond cap and do not lower the 90% floor to force a multiplier. No probability offset; no K15 credit; K3 floor legs are allowed at any width but remain subject to the same player/series constraints.

| Target | N_min (at 90¢) | N_cap | Gate | Public result |
|---|---:|---:|---|---|
| 100x | 44 | 51 | `N_min <= n <= N_cap` and `product_ask <= 1/100` | 0 eligible ladders |
| 250x | 53 | 61 | same with `1/250` | 0 eligible ladders |
| 500x | 59 | 68 | same with `1/500` | 0 eligible ladders |
| 1000x | 66 | 76 | same with `1/1000` | 0 eligible ladders |

### Dabble 16-leg rules

- Exactly **16 legs** (`15`/`17` rejected); one sport/date per prototype slip; `validate_ticket` enforces `platform="dabble"`.
- Same mandatory gates; every leg must be `clean_v3` (floor legs `*PROT` YES ask>=.96; ordinary `mid>=.90`, width<=5; K7/K14 keep).
- Rank within the sport by `mid` descending (two-sided anchor; ties width, age, ticker); never a one-sided top price.
- B3 per-game cap `<= 3` legs/game stays as a **variance control** (not accuracy); boosters <=2; max 1 game-level leg/game; max 1 non-player leg/game/series; one per player.
- If fewer than 16 clean independent legs remain, **no slip**; switch players at the same tier or skip the slate; never fill with a sub-90% leg.
- Plain-dollar stake ($1.00 shadow); auto cash-out locked OFF; K3 floor applies.

## 3. New public-data validation (per sport, chronological splits)

### Rule-slice and selected-rule metrics

K7 public proxy does **not** reproduce the CLA-789 place-result gap at the same strength: on NBA holdout 90%+ legs, kept `d = +0.48pp` (n 1,082) vs dropped `+0.05pp` (n 594), gap `+0.43pp`, game-clustered SE 1.33pp, t 0.33; NBA 93–96¢ gap `+7.17pp` but t 1.23 (n 347/35). NFL test 90%+ gap `+0.27pp`, t 0.33 (n 1,003/1,551); NFL 93–96¢ +3.07pp, t 1.64. The public proxy therefore neither confirms nor overturns CLA-789; K7 stays a forward-only CLA-789 candidate.

K14 public proxy is mixed and sign-flipping: NBA test keep `-1.33pp` vs drop `-0.89pp` (gap -0.44, t -0.41); NBA holdout -1.27 vs -0.36; NCAAB test -0.26 vs +0.15 (gap -0.41, t -0.62); NCAAB holdout -0.39 vs +0.32; NCAAF test +0.19 vs -0.25; NHL test +1.05 vs +2.11. Tail-total NO keep/drop also flips by sport (NBA holdout keep +1.20pp vs drop +1.83pp; NCAAB test keep +0.36 vs drop +0.47; NHL holdout keep -1.92 vs drop -5.69; NCAAF test keep +2.14 vs drop +0.30). This agrees with CLA-789: K14 is exposure/compliance only.

K9 v2 public proxy (NHL `player_no`, holdout): kept `d = -0.40pp` (n 572) vs dropped `+0.66pp` (n 486), gap `-1.05pp` — dropped legs do better, same wrong sign as CLA-789. Reject as accuracy; optional seatbelt only.

Middle flags on public proxy: flagged legs have lower hit-minus-mid than unflagged in NBA/NCAAB/NCAAF (e.g., NCAAB test flagged -0.40pp vs unflagged +0.59pp; NBA test -1.86 vs +1.27; NCAAF test -0.54 vs +0.67), but the flag covers thousands of game lines and the prior walk-forward folds flipped sign; research shadow only, no live veto.

`V3_CLEAN` (the full production rule set) OOS:

| Sport | Split | n (games/dates) | Hit | Mean p=mid | Gap hit−p | Brier | ECE | Net profit | SE gap G/D (max) | t gap | SE profit G/D (max) | t profit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| NBA | test | 496 (248/33) | 0.9254 | 0.9387 | -1.33pp | 0.0693 | 0.0133 | -2.54pp | 0.0117/0.0103 (0.0117) | -1.14 | 0.0117/0.0103 (0.0117) | -2.17 |
| NBA | holdout | 1,357 (145/22) | 0.9293 | 0.9278 | +0.14pp | 0.0660 | 0.0155 | -1.21pp | 0.0069/0.0075 (0.0075) | +0.19 | 0.0069/0.0075 (0.0075) | -1.62 |
| NFL | test | 1,003 (64/27) | 0.9372 | 0.9342 | +0.30pp | 0.0587 | 0.0113 | -0.87pp | 0.0086/0.0076 (0.0086) | +0.35 | 0.0086/0.0076 (0.0086) | -1.01 |
| NFL | holdout | 80 (39/12) | 0.9500 | 0.9381 | +1.19pp | 0.0476 | 0.0180 | +0.29pp | 0.0242/0.0176 (0.0242) | +0.49 | 0.0242/0.0176 (0.0242) | +0.12 |
| NHL | test | 262 (222/32) | 0.9237 | 0.9187 | +0.50pp | 0.0704 | 0.0173 | -0.73pp | 0.0162/0.0134 (0.0162) | +0.31 | 0.0162/0.0134 (0.0162) | -0.45 |
| NHL | holdout | 620 (139/19) | 0.9129 | 0.9192 | -0.63pp | 0.0801 | 0.0310 | -1.99pp | 0.0137/0.0109 (0.0137) | -0.46 | 0.0136/0.0107 (0.0136) | -1.46 |
| NCAAB | test | 1,858 (1,044/28) | 0.9263 | 0.9250 | +0.13pp | 0.0684 | 0.0120 | -1.71pp | 0.0064/0.0087 (0.0087) | +0.15 | 0.0064/0.0087 (0.0087) | -1.96 |
| NCAAB | holdout | 1,300 (658/19) | 0.9208 | 0.9275 | -0.67pp | 0.0730 | 0.0147 | -2.12pp | 0.0075/0.0065 (0.0075) | -0.90 | 0.0075/0.0064 (0.0075) | -2.83 |
| NCAAF | test | 1,287 (708/43) | 0.9277 | 0.9291 | -0.14pp | 0.0665 | 0.0151 | -1.38pp | 0.0071/0.0070 (0.0071) | -0.19 | 0.0072/0.0071 (0.0072) | -1.92 |
| MLB | all | 0 | — | — | — | — | — | — | — | — | — | — |

**Train-selected candidate (sport-local):** NCAAB **`M90_ALL`** (`mid >= 0.90`; research-only per accepted CLA-781/789 scope). All splits: train n=796 (games=445, dates=115), hit 0.9447, mean p 0.9247, gap +2.00pp, Brier 0.0526, ECE 0.0200, profit +0.93pp, SE gap 0.0111/0.0112 (max 0.0112), t gap +1.79, SE profit 0.0111/0.0112 (max 0.0112), t profit +0.83. Test n=3,988 (1,098/28), hit 0.9203, p 0.9188, gap +0.15pp, Brier 0.0733, ECE 0.0069, profit -1.86pp, SE gap 0.0051/0.0054 (max 0.0054), t gap +0.28, SE profit 0.0051/0.0054 (max 0.0054), t profit -3.42. Holdout n=2,821 (692/19), hit 0.9195, p 0.9204, gap -0.09pp, Brier 0.0740, ECE 0.0082, profit -1.69pp, SE gap 0.0060/0.0052 (max 0.0060), t gap -0.14, SE profit 0.0060/0.0052 (max 0.0060), t profit -2.81. No live promotion; no t ≥ 3. All other sports selected NONE due insufficient train clusters.

Other public checks: YES props missing `*PROT` (research only) NBA holdout n=2,048 hit 0.8940 vs p 0.8838 (gap +1.02pp, Brier 0.0944, t profit -1.03); NFL test n=538 hit 0.9052 vs p 0.8744 (gap +3.08pp, Brier 0.0867, t profit +1.15). These remain **excluded** by the mandatory `*PROT` gate; they cannot be promoted.

### Ladder feasibility, Dabble 16-leg, B3, and multiplier efficiency on public data

Clean-pool supply per sport/date (max clean legs on one date; dates meeting 44 / 66): NBA max 30 (0/0), NFL 13 (0/0), NHL 26 (0/0), NCAAB 110 on 2026-12-05 (16/5), NCAAF 99 on 2026-10-03 (9/5), MLB none. Despite NCAAB/NCAAF supply, **no Kalshi ladder ticket passed the accuracy-first cap gate**; ledger ladder rows are all n=0. Worked example below shows why.

Dabble `D16_CAP3` (exactly 16, B3 <=3/game) OOS: NBA holdout n=8 hit 0.375 vs p 0.399 profit -17.73pp; NFL test n=3 hit 0 profit -100pp; NHL holdout n=7 hit 0.286 vs p 0.338 profit -28.93pp; NCAAB test n=22 hit 0.318 vs p 0.342 profit -24.25pp; NCAAB holdout n=11 hit 0.273 vs p 0.354 profit -34.41pp; NCAAF test n=8 hit 0.375 vs p 0.362 profit -6.48pp. Uncapped comparator has more slips (NBA holdout n=16 hit 0.500/profit +13.41pp; NFL test n=26 hit 0.462/profit +7.33pp) but is not superior consistently and does not alter the rule: B3 stays a variance control; no Dabble live promotion.
B3 leg-level public proxy: ≤3/game vs 4+/game (uncapped 16-leg proxies): NBA holdout hit 0.9508 vs 0.9403; NFL test 0.8947 vs 0.9550 (4+ better); NHL holdout 0.9182 vs 0.8673; NCAAB no 4+ slips. No accuracy basis; keep cap as variance control.

Multiplier efficiency: 16-leg proxy fair multiplier is about 2.3–2.6×; long-ticket hit rates collapse as legs grow (ledger `MULT_REF_SIZE_*` rows, full data in `variant_ledger.csv`). At 45 legs the CLA-789 ticket gap compounds to ~0.55×; 100x+ requires ≥44/53/59/66 legs at 90% floor (or 90/108/122/135 at 95%). The cap rule `ceil(1.15*N_min)` bounds excess leg count at +15%; do not chase multiplier by relaxing `mid>=0.90`, adding legs beyond cap, or taking a tighter tier.

## 4. Worked examples (actual rows from the public file)

### Example 1 — K7 NBA player group (actual 2026-12-03, `CHIBHIELD8`)

| Ticker | Stat | Ask | Mid | y | K7 decision |
|---|---|---:|---:|---:|---|
| `KXNBAAST-26DEC03CLECHI-CHIBHIELD8-6` | AST | 0.95 | 0.94 | 1 | **KEEP** — max mid saves this rung |
| `KXNBAPTS-26DEC03CLECHI-CHIBHIELD8-20` | PTS | 0.85 | 0.83 | 1 | **EXCLUDE** (`k7_nba_drop`); dropped winner |
| `KXNBAREB-26DEC03CLECHI-CHIBHIELD8-6` | REB | 0.85 | 0.83 | 0 | **EXCLUDE** (`k7_nba_drop`); dropped loser |

One leg per player; keep the max-mid rung, never both rungs and never a mixed YES/NO; switch player if the safest rung is unavailable. No probability offset is applied; this is a filter only. On the public proxy this group shows the two-sided nature: K7 removes one winner (PTS) and one loser (REB) while keeping the AST winner; across the dataset the aggregate gap is small (NBA holdout 90%+ +0.43pp, t 0.33), so it does not meet promotion.

### Example 2 — K3 protected-star floor and near-miss

- A `*PROT` YES player prop at **97¢ ask** (bid 93¢, 4¢ width) **passes**: `is_floor=True`, `k3_pass=True`, no width cap; it is eligible for floor slot and tier 1. CLA-789 settled 98/98 such legs (mean ask 0.975; exact one-sided 95% lower bound 0.970); the 10 legs wider than 2¢ went 10/10. **Keep width cap off.**
- A `*PROT` YES at **95¢ ask** fails `ask >= 0.96`: **DROP** (`yes_prop_below_96c_floor`); do not round to 96 or treat it as ordinary. CLA-789 90–96¢ band ran 240/280 = 0.857 vs 0.923 ask (−6.6pp), width did not rescue it.
- A YES player prop **missing `*PROT`** at any price is **DROP** (`yes_prop_missing_prot`), even if the 85–95¢ public proxy shows 90.5% hit (NFL test n=538, gap +3.08pp); it is not eligible.
- Public file has **0** `*PROT` tickers and asks capped at 95¢, so K3 coverage is zero here; it remains an inherited CLA-789 high-priority shadow rule.

### Example 3 — Ladder gate: NCAAB 100x top-prefix (actual 2026-11-02 clean pool)

NCAAB had 110 clean legs on 2026-12-05, but the first date with at least the 51-leg cap on 2026-11-02 supplied 51 clean legs after K7/K14/mid>=.90/width<=5. Accuracy-first top-mid prefix at the cap had `product_ask = 0.054297`, fair multiplier `1/0.054297 = 18.42x` — far below 100x. Gate output: `allowed=False, reason=MULTIPLIER_BELOW_TARGET, n=51, n_min=44, n_cap=51`. To reach 100x at 51 legs requires geometric mean ask `<= 100^(-1/51) = 0.9136`; this pool's top 51 average ~0.9445, so the gate fails closed. Do not add leg 52-100 or lower `mid>=0.90` to force it.

Hypothetical threshold arithmetic for illustration: 44 legs all at 0.90 gives `1/0.90^44 = 103.1x` (allowed if all pass clean gates), 53 at 0.90 = 267x, 59 at 0.90 = 500x, 66 at 0.90 = 1046x. Higher asks increase required leg count; if the clean budget cannot reach target inside `N_cap`, no ladder ticket. For 250x/500x/1000x, required min legs at 90c are 53/59/66 and caps 61/68/76; public ledger rows are 0. If a **strategy** says a 97¢ *PROT floor player is capped, switch to a different player at the same floor tier (e.g., another 97¢ *PROT YES); never take a 94¢ rung.

### Example 4 — Dabble 16-leg slip (actual 2026-12-06 NBA, cap <=3/game)

First available clean `D16_CAP3` slip has exactly 16 legs; four illustrative legs:

| Ticker | Type/side | Ask | Mid | y |
|---|---|---:|---:|---:|
| `KXNBASPREAD-26DEC06PHXHOU-HOU32` | game_team/no | 0.95 | 0.94 | 1 |
| `KXNBAAST-26DEC06MILUTA-UTABSENSABAUGH28-6` | player_no/no | 0.95 | 0.94 | 1 |
| `KXNBAPTS-26DEC06LACMIN-MINJBERINGER19-15` | player_no/no | 0.95 | 0.94 | 1 |
| `KXNBAPTS-26DEC06LACMIN-MINRGOBERT27-20` | player_no/no | 0.95 | 0.94 | 1 |

Product mid = **0.381551**, all-hit = **1**, $1.00 stake is the shadow unit. The slip passes exact-16, K3/K7/K14, mid>=.90, width<=5, per-game <=3, boosters <=2. If only 15 clean legs exist, **no slip**; do not add a 0.88 leg or a duplicate player to reach 16. No Dabble live promotion; actual Dabble odds/settlement are absent.

### Example 5 — Pre-bet audit / same-tier replacement / exposure

- Base pre-bet audit actions on 47,391 rows: **KEEP 8,660; EXCLUDE 36,434; REQUOTE 2,297**; `clean_v3` rows 9,010. Reasons (overlap allowed): `k14_series_drop` 26,448; `mid_below_90` 25,230; `width_gt_5` 4,518; `stale_quote_requote` 2,297; `middle_shadow_only` 20,863; `k7_exposure_drop` 3,716; `k7_nba_drop` 2,627.
- For an exposure cap replacement, if a tier-1 floor player is capped, call `choose_same_tier_replacement`; it rejects a tier-3 candidate (e.g., unchanged 0.94 mid) and only returns a different floor player at `*PROT YES >=96¢`; if none exists it raises/refuses rather than taking the tighter rung.
- Shadow leg example from an actual clean test row (NCAAB 2026-11-01 `KXNCAAMBSPREAD-26NOV01NDVILL-ND9`): `mid=0.92`, `width_c=4.0`, `prebet_action=KEEP`, `prebet_reasons=["middle_shadow_only"]`, `eligible_v3=True`, `selection_effect=none_shadow_only`, `would_order=false`, `y=1`, `d=0.056052`.

## 5. Shadow-output schema

One JSONL row per candidate leg per decision attempt (`cla819.leg_rules.shadow.v1`):

```json
{
  "schema": "cla819.leg_rules.shadow.v1",
  "sport": "NCAAB",
  "date": "2026-11-01",
  "game": "NCAAB:26NOV01NDVILL",
  "ticker": "KXNCAAMBSPREAD-26NOV01NDVILL-ND9",
  "series": "KXNCAAMBSPREAD",
  "side": "no",
  "leg_type": "game_team",
  "stat_family": "Spread",
  "player": "",
  "team": "",
  "ask": 0.94,
  "bid": 0.90,
  "mid": 0.92,
  "p_leg": 0.92,
  "width_c": 4.0,
  "quote_age_min": 30.0,
  "flags": {
    "k7_keep": true, "k7_dropped": false,
    "k14_keep": true, "k14_dropped": false,
    "k3_pass": true, "is_floor": false,
    "k9_keep": true, "middle": true, "mixed": false,
    "booster": true, "right_tail_breakout": false
  },
  "prebet_action": "KEEP",
  "prebet_reasons": ["middle_shadow_only"],
  "eligible_v3": true,
  "selection_effect": "none_shadow_only",
  "would_order": false,
  "fee": 0.003948,
  "y": 1.0,
  "d": 0.056052
}
```

One JSONL row per ticket/slip (`cla819.ticket.shadow.v1`): `platform` (`kalshi`/`dabble`), `sport`, `date`, `n_legs` (<=76 ladder cap; exactly16 for Dabble), `protected_picks`, `auto_cash_out` (must be false), `stake_dollars`, `product_ask`, `product_mid`, `ticket_fee`, `mult_fair = 1/product_ask`, `p_win_mid = product_mid`, `exp_misses = sum(1-mid)`, `selection_effect="none_shadow_only"`, `would_order=false`, `y`, `d`, `failure_labels`. Every record is shadow-only; no action path exists in this prototype.

## 6. Prototype implementation (stdlib Python in `analyze.py`)

Core functions implemented and tested: `annotate_flags` (K7/K7b/K14/K9/middle/booster/floor), `audit_leg` (KEEP/EXCLUDE/REQUOTE/DROP + reasons), `choose_same_tier_replacement`, `validate_ticket` (exact16, Protected Picks, *PROT/96¢, width/mid, independence, boosters, dollar stake, auto cash-out OFF), `independent_pick`, `ticket_metrics`, `ladder_n_min`, `ladder_n_cap`, `ladder_gate`, `build_ladder_pool`, `build_dabble_pool`, `shadow_leg_record`, `shadow_ticket_record`, `compute_metrics` (game/date clustered SE), `select_on_train` (train only). Representative pseudocode:

```python
# v3 leg gate
p_leg = (bid + ask) / 2
k3_pass = !(leg_type == "player_yes") or (ticker.endswith("*PROT") and ask >= 0.96)
ordinary = is_floor or (mid >= 0.90 and width_c <= 5.0)
clean_v3 = k3_pass and ordinary and k7_keep and k14_keep

# K7/K14 are filters only; never probability offsets.
# K9 keeps <=3 NHL PTS/AST NO per team for exposure ledger only.
# middle is shadow-only; no K15 correlation credit.

# ladder gate: single-sport/date clean pool, accuracy-first top-mid prefix
n_min = ceil(log(M) / log(1/0.90))     # 44,53,59,66
n_cap = ceil(1.15 * n_min)             # 51,61,68,76
if n_min <= n <= n_cap and 1/product(ask) >= M:
    allowed = True
else:
    fail closed  # never add legs or lower floor to force M

# Dabble: exactly 16 clean legs; cap <=3/game (variance control); boosters<=2
# use mid ranking, never one-sided top price; switch tier player rather than lower tier
```

## 7. Risks, limitations, and false-positive checks

1. **Source gap** — derived CLA-789 exports were absent; prior numbers are cited from the embedded report, while new numbers are a public 85–95¢ proxy, not the placed-ticket universe. Do not merge them into one pooled estimate.
2. **K7 regime risk** — CLA-789 showed negative weeks before Nov 23; public proxy NBA holdout is only +0.43pp (t 0.33), not a confirmation. Keep K7 as a filter, monitor weekly kept−dropped gap with a two-consecutive-negative-week auto-suspend; never convert to an offset.
3. **Protected floor sparsity** — K3 98/98 is small and high-uncertainty; zero public coverage. Keep 96¢ floor arbitrary of width, no width cap, and require forward n>=200 before any promotion.
4. **K14/middle/K9 misuse** — signs flip by sport and week; do not use them as accuracy selectors. K9 optional stake-share seatbelt only. Middle stays research shadow and is not a live hard veto on current evidence.
5. **Ladder cap/gate** — all current public ladders fail accuracy-first cap; relaxing 90% floor or adding legs beyond cap would violate the priority on hit probability. Do not chase headline multiplier; no live ladder.
6. **Dabble proxy** — 16-leg proxy has small n and uses Kalshi asks, not actual Dabble no-vig; B3 is variance control only. Never fill a 16-leg slip with a sub-90% leg; exact 16 enforced.
7. **Multiple testing** — 648 ledger rows across variants/sports/splits; forward criteria must be preregistered and not recycled from these tables. All positive OOS effects are below t 3.
8. **Cluster inference** — public tables report both game and date SEs and use the larger; small-cluster cells (NFL/NCAAF) are uncertain.
9. **Rules fixed, not learned** — rule definitions were inherited from CLA-749/789; this is a frozen-rule validation, not out-of-sample discovery. Dec 27+ remains sealed.

## 8. Promotion criteria and recommended next tests

All forward tests use games from Dec 27, 2026 onward (currently sealed), report hit rate, calibration, Brier, ECE, sample sizes, game- and date-clustered SEs (larger), and require `t >= 3` plus Blaine's approval. No live use from this report.

| Item | Current status | Forward promotion / next test |
|---|---|---|
| K7 NBA 80–96¢ max-mid filter | CLA-789 promote-candidate, not promoted; public proxy null-to-weak | Continue weekly kept−dropped gap; promote only forward game-clustered t>=3 over ≥1,500 dropped legs, no week <−2 SE; ticket excess-miss gap >0 over ≥100 forward tickets. Auto-suspend after 2 negative weeks. |
| K3 *PROT YES >=96¢ no width cap | Shadow/high priority; public zero coverage | Collect ≥200 forward unique 96¢+ *PROT legs; hit>=ask and exact 95% lower bound >= mean ask−1pp; ≥30 wide>2¢ legs hit>=ask. Keep width cap off. |
| K9 v2 NHL PTS/AST NO ≤3/team | Rejected as accuracy (prior; public wrong sign) | Exposure ledger only. Re-open only if ≥150 forward team groups show dropped d < kept d at t>=3. |
| K14 series cap / middle veto | Exposure only; middle research shadow | No accuracy claim; no offset. Re-open middle only if ≥100 forward spread×total pairs show t>=3. |
| Tail-total NO / alt-spread boosters | No accuracy support; public mixed | Forward shadow per sport: distinct game boosters ≤2/slip; minimum 100 legs per sport; require calibration gap positive and t>=3 before any inclusion rule; currently no dedicated selector. |
| Ladder-size hypothesis (small vs long) | Public NCAAB small 4-leg proxy positive but t<1; no ladders pass cap | Shadow single-sport clean ladder builder; require all-hit/calibration improvement vs 5-leg and t>=3; monitor realized multiplier vs product ask; never relax floor/cap. |
| Dabble 16-leg exact slip | Shadow only; B3 variance control | Actual Dabble odds/settlement only; compare cap3 vs uncapped on ≥100 forward slips; require t>=3 and calibration; always exactly16, no sub-90 fill. |
| Pre-bet/post-mortem audit | Required before any live consideration | Run on every slate; fail closed on missing *PROT/96¢, ticker/sport, date, conflict, invalid stake, exact16; log all flags/reasons and settled y/d; review weekly for leakage/regime breaks. |

## 9. Reproduce

From `/home/node/Projects/daex-cloud-bundles`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-819/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-819 -p 'test_*.py' -v
```

Deliverables: `report.md`, `analyze.py`, `test_analyze.py`, `variant_ledger.csv` (648 rows: 28 leg/rule/family variants × 6 sports × 3 splits, 72 ladder feasibility rows, 36 Dabble rows, 36 B3 leg rows). No `__pycache__`, no database/network access, no orders, no git mutations.
