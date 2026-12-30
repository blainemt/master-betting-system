historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-825: Leg-Selection Rules: Pass 3 Follow-through on CLA-768 Sharp-Book Gates, Translator Calibration, and Ladder Feasibility

**Worker:** Architect / Professor. **Task:** `daexretry1_00-cla-825`. **Mode:** research, specification and prototype only. I placed no bets, created or accepted no RFQ, opened no protected database, queried port 8787 or a live model, edited no production code, restarted no daemon, made no network call, and made no git commit or push. This report builds on the supplied CLA-768 report and the earlier local-extract passes CLA-814 and CLA-822. It does **not** repeat their placed-ticket panels, timing/width buckets, player pair classes, baseline >=90c archetypes, same-game Total x Spread pair test, or baseline 16-leg slips.

**Worked dollar examples are illustrative arithmetic, not observed bets or fills.** The historical extract is pregame Kalshi 85-95c data; every historical date was already researched, so results here are not blind and no forward result is claimed.

## 0. Verdict

**NO NOMINATION. No new leg-selection rule, translator recalibration, or ladder route is promotable from this pass.**

This pass predeclares **96 new sport-specific variants `V4497-V4592`** (16 per core sport; 288 ledger rows):

| Outcome | Variants | What it covers |
|---|---:|---|
| `UNTESTABLE (train sample below floor)` | 80 | Almost all high-price depth, booster-gate, slip and pair cells: NBA/NHL have zero train rows; NFL train is thin; NCAAB/NCAAF lack player props; MLB has zero rows; NCAAF has no December holdout; slips have fewer than 100 train slips. |
| `KILL (fails train calibration)` | 4 | NCAAB `ML>=93c`, NCAAB game right-tail 85-90c proxy, NCAAF game right-tail 85-90c proxy, and NCAAF booster `>=92c` quote `<=120m`. |
| `diagnostic only` | 12 | Six `ask+1c` booster execution stresses and six cross-game booster pair diagnostics. |

Key results:

1. **The local extract cannot test CLA-768's sharp-book gates directly.** It has no `sharp_p`, `sharp_age_min`, `sharp_books`, `sharp_p_fit`, book timestamp, steam delta, live phase, injury snapshot, RFQ fill or actual payout field; every row is pregame, max ask is 95c, and historical tickers carry no `*PROT` suffix. Those live rules remain specification and payload guards, not backtested facts. This pass tests only **quote-based proxies**: at the `>=92c` booster floor, quote freshness, width and a `+1c` execution stress. These proxies cannot replace a live sharp feed.
2. **New high-price depth cuts do not clear train significance.** NCAAB `ML>=93c` has train +1.30pp over mid (502 legs, t 0.89; ROI +0.25%), test +3.65pp (144 legs, t 1.87), but holdout -5.42pp (25 legs) and fails the train gate, so **KILL**. NCAAB `Total>=93c` has train n=10 only, test +0.98pp (2,124 legs, t 1.10) and holdout +0.82pp (1,143 legs, t 0.92) yet ROI is negative (-3.03% test / -1.43% holdout), so it is **UNTESTABLE**. NCAAF `Total>=93c` train n=29, test +1.77pp (1,135 legs, t 1.87) but no holdout and negative test ROI (-3.69%), so **UNTESTABLE**.
3. **Game-market 85-90c right-tail proxies fail training in both sports with enough train data.** NCAAB: train 202 legs, +3.88pp over mid (t 1.40), ROI -8.26%; test 3,450 legs, -0.61pp. NCAAF: train 143 legs, +0.81pp (t 0.18), ROI -2.91%; test 4,513 legs, -0.61pp. Both are **KILL**. True sub-85c breakout legs remain outside the extract and unverified.
4. **Booster quote/execution proxies do not establish a sharp gate.** NCAAF booster `>=92c` quote `<=120m`: train 130 legs, +3.82pp (t 1.53), but test 3,625 legs and -0.79pp vs mid / -3.04% ROI; it is **KILL** on train significance. NCAAB fresh quote (`<=120m`) has train n=51, +0.31pp, ROI -20.74%; test -0.06pp, ROI -3.02%. Adding 1c to the entry ask makes every populated booster cell worse (NCAAB train ROI -21.52%, test -3.84%, holdout -2.63%; NCAAF test -4.08%). These are telemetry flags, not a price edge.
5. **New Dabble 16-leg and booster-sleeve constructions remain noisy and unpromoted.** The stricter `max1/game` exact-16 NCAAB slip is feasible on 18 train dates (33.33% all-hit vs 17.09% product, +16.24pp, t 1.47) but slows to 26 test dates (38.46% vs 35.21%) and 14 holdout dates (28.57% vs 36.88%, -8.31pp). The `max2/game, <=4 legs <90c` rule gives NCAAB train 11 slips (36.36% vs 18.95%, +17.41pp, t 1.21), test 27 slips (37.04% vs 35.14%), holdout 19 slips (21.05% vs 36.38%, -15.33pp). The cross-game booster 16-slip on NCAAB is 4 train slips (0% all-hit vs 4.95% product), 26 test (42.31% vs 34.61%), 14 holdout (28.57% vs 36.78%). All are **UNTESTABLE** (<100 train slips) and exact-16/caps stay hard.
6. **Cross-game extreme-tail booster pairs do not show harmful positive clustering.** NCAAB test: 3,516 deterministic cross-game pairs / 1,165 games / 27 dates, joint misses 20 vs 30.63 expected, R 0.653 (SE 0.163), residual rho -0.0353 (SE 0.0184) — negative/conservative; holdout 2,204 pairs / 724 games / 19 dates, R 1.090 (SE 0.295), rho -0.0089 (SE 0.0251) — consistent with independence. NHL test rho -0.1002 (SE 0.0373), R 0 (0 joint misses vs 2.23 expected) — negative/conservative; holdout inconclusive. NCAAF test R 0.710 (SE 0.226), rho -0.0199 (SE 0.0224) — inconclusive. NBA/NFL tests are too small or untestable. Cross-game boosters remain the default; no same-game uplift or p_leg multiplier is justified.
7. **A blanket Kalshi-mid logistic translator makes calibration worse, not better.** Fit on training rows only, the sport-level logistic recalibration gives NFL test Brier improvement of only 0.000009 (N=5,005), NCAAB 0.000007 (N=9,644), and NCAAF **-0.000791** (worse; N=10,293, model calibration -2.81pp, t -5.19). NBA/NHL have zero train rows. Reject blanket mid recalibration; keep CLA-768's per-market SD fix (`sharp_p_fit`) in shadow. Price-band calibration is mostly within ±1-2pp; no stable price-band edge survives all splits.
8. **Historical rulebook-constrained ladder supply still does not reach 100x.** Using only local 85-95c legs, max 35 legs, max 3/game, one player per player, one Total and one Spread per game, and the CLA-814/822 breakout cap (<=9 legs and <=40% share), **zero of 202 sport-dates with candidates reached 100x**. Best observed date ceilings: NBA **66.823x**, NCAAF **63.231x**, NCAAB **63.109x**, NHL **16.877x**, NFL **6.740x**; MLB has zero rows. Those are optimistic best-price ceilings before probability floors/fees. A $5 stake at 66.823x would return only about $334.12 gross, below the $500 gross needed for 100x. This extends CLA-768's live-pool `LADDER_INFEASIBLE` conclusion to the historical extract.
9. **Accounting:** runtime scan finds prior global cumulative index **4,496** and prior strict sport-specific counts NBA 809, NFL 954, NHL 855, NCAAB 920, NCAAF 777, MLB 19. This pass adds 96 variants to reach global **4,592**; sport cumulative counts NBA **825**, NFL **970**, NHL **871**, NCAAB **936**, NCAAF **793**, MLB **35**. Global two-sided Bonferroni z at 4,592 is **4.399**. No sport is pooled in any feature, calibration, Brier score, pair test, slip or ladder ceiling.

## 1. Data, checksum, isolation and audit

- **Local source:** `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz` in this worktree. The dataset is not committed. No network request, fallback data or protected database was used.
- **Full-file SHA-256 expected and observed:** `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` (verified before parsing).
- **Rows:** **50,022** raw, **50,022** retained. Excluded: non-core **0**, date after 2026-12-26 **0**, invalid outcome/parse **0**, non-pregame (`minutes <= 0`) **0**, ask outside 0.85-0.95 **0**, duplicate `(sport, ticker, side)` **0**. All rows are pregame; Historical tickers contain **0** `*PROT` suffixes; maximum retained ask is **0.95**; no row reaches the live 96c YES player-prop floor.
- **Strict sport isolation:** each sport is loaded, audited, fitted and backtested separately with its own ticker prefix and token whitelist. No sport's parameters, calibration, rankings, pair stats or slips are pooled with another sport. MLB has zero rows and is spec-only.

| Sport | Ticker prefix | Raw / retained | Train | Test | Holdout | Retained dates | Player rows |
|---|---|---:|---:|---:|---:|---|---:|
| NBA | `KXNBA` | 13,615 | 0 | 4,657 | 8,958 | 2026-10-21..2026-12-26 | 6,105 |
| NFL | `KXNFL` | 5,910 | 402 | 5,005 | 503 | 2026-09-27..2026-12-26 | 5,407 |
| NHL | `KXNHL` | 2,203 | 0 | 702 | 1,501 | 2026-10-21..2026-12-26 | 1,059 |
| NCAAB | `KXNCAAMB` | 17,478 | 2,004 | 9,644 | 5,830 | 2025-11-03..2026-12-23 | 0 |
| NCAAF | `KXNCAAF` | 10,816 | 523 | 10,293 | 0 | 2026-08-27..2026-11-28 | 0 |
| MLB | `KXMLB` | 0 | 0 | 0 | 0 | none | 0 |

- **Ticker verification:** every retained ticker matches its sport prefix and allowed token; mismatches **0** in every sport. Tokens: NBA GAME 6 / SPREAD 3,340 / TOTAL 4,164 / REB 1,769 / 3PT 1,593 / PTS 1,530 / AST 1,213; NFL GAME 5 / SPREAD 295 / TOTAL 203 / PASSYDS 391 / REC 1,642 / RECYDS 2,260 / RSHYDS 1,114; NHL PTS 1,059 / SPREAD 320 / TOTAL 824; NCAAB GAME 2,194 / SPREAD 5,466 / TOTAL 9,818; NCAAF GAME 433 / SPREAD 6,030 / TOTAL 4,353.
- **Splits:** train `<= 2026-09-30`; test `2026-10-01..2026-11-30`; holdout `2026-12-01..2026-12-26`. All selects, fits and thresholds use training only; test and holdout are reported for every variant.
- **Price/outcome conventions:** `mid = (bid + ask)/2`; `width = ask - bid`; taker fee per contract `fee(P) = 0.07 * P * (1 - P)` with P in dollars; `cost = ask + fee(ask)`; profit = `outcome_hit - cost`; ROI denominator = total cost; calibration = mean outcome minus mean probability; Brier = `mean((p - outcome_hit)^2)`; SE is the larger finite game-clustered or date-clustered SE.
- **Missing live inputs:** `live_phase`, `commence_utc`, `book_read_timestamp`, `sharp_book_quote`, `steam_60m_delta`, `injury_snapshot`, `rfq_fill_fair`, `actual_ticket_payout`. CLA-768's sharp-book and live-feed results therefore remain prior evidence, not regenerated here.

## 2. What this pass adds beyond CLA-768, CLA-814 and CLA-822

| Open item in prior work | New test here | Result |
|---|---|---|
| CLA-814 tested `>=90c` and `>=92c` protected player floors and `>=90c` Total/Spread boosters | Test `>=93c` and `>=94c` player YES floors, `>=93c` ML, `>=93c` Total and Spread boosters | No nomination; NCAAB ML>=93c KILL; sparse/untestable elsewhere |
| CLA-814's right-tail proxy was player-YES 85-90c | Test game Total/Spread 85-90c right-tail proxy | NCAAB and NCAAF KILL on train significance |
| CLA-822 tested overall timing/width buckets | Cross quote `<=/>120m` and width `<=/>2c` at booster `>=92c`; add `+1c` entry stress | No clear gate; NCAAF fresh quote KILL; +1c worsens all populated cells |
| CLA-814/822 baseline 16-leg slips allowed max 3/game | Test exact-16 max1/game, max2/game with <=4 legs below 90c, cross-game boosters-only 16, and 8-leg booster sleeve | All under train sample floor; holdout weak/negative |
| CLA-814 tested same-game Total x Spread and a deterministic cross-game control | Test cross-game extreme-tail booster pair R/rho on all testable dates | NCAAB/NHL negative-conservative or near independent; no positive clustering |
| CLA-768 proposed SD translator fix; no local translator recalibration test | Fit sport-level logistic mid recalibration on train only and price-band calibration | Blanket logistic does negligible/worse; per-type SD fix stays shadow |
| CLA-768 live ladder feasibility on one Dec 28 pool | Historical rulebook-constrained max multiplier per sport-date | Zero of 202 candidate dates reached 100x; max 66.823x |

## 3. Explicit leg-selection rulebook

### 3.1 Platform, sport and global gates

| Gate | Hard rule | Veto / status |
|---|---|---|
| Sport | Core 6 only: NBA, NFL, NHL, NCAAB, NCAAF, MLB; single sport per ticket/slip and per model | `VETO_NON_CORE_SPORT`, `VETO_MIXED_SPORT` |
| NCAAB / MLB | NCAAB remains research-only, no live Kalshi/Dabble tickets; MLB is spec-only (zero local rows) | `VETO_NCAAB_LIVE`, `MLB_SPEC_ONLY` |
| Kalshi Protected Picks | **Enabled on every Kalshi parlay/combo**; missing/unknown rejects | `VETO_PROTECTED_PICKS_DISABLED` |
| YES player prop `*PROT` | Case-sensitive `*PROT` mandatory on every **YES player prop**; no suffix means reject | `VETO_MISSING_PROT_SUFFIX` |
| Live YES prop floor | Kalshi `*PROT` YES player-prop ask must be **>=96c** | `VETO_PROT_YES_UNDER_96` |
| Player NO ceilings | No live player NO ceiling legs | `VETO_PLAYER_NO_CEILING_LIVE` |
| Phase | Pregame only; start passed or phase unknown = block | `VETO_NOT_PREGAME` |
| Stake / cash-out | Positive USD <=2 decimals; **auto cash-out locked OFF** | `VETO_INVALID_USD_STAKE`, `VETO_AUTO_CASHOUT_MUST_BE_OFF` |
| Quote | Live quote age <=60s (current book read), bid >=0.30, width <=8c, price 80-99c | `VETO_STALE_QUOTE`, `VETO_BID_FLOOR`, `VETO_MAX_WIDTH`, `VETO_PRICE_BAND` |
| Leg count | Kalshi 1-35; Dabble **exactly 16** | `VETO_KALSHI_LEG_COUNT`, `VETO_DABBLE_NOT_16` |
| Duplicates / game cap | One leg per player; one exposure per `(game, player, stat_family, side)`; max 3 legs/game; no opposite sides of same market; max one line/total per game | `VETO_DUPLICATE_PLAYER`, `VETO_MAX_LEGS_PER_GAME`, `VETO_OPPOSITE_SAME_MARKET` |
| Teams / stacks | Dabble max 2/team, max 2 correlated same-team stacks; no QB/teammate conflicting script | `VETO_TEAM_STACK`, `VETO_U_NFL_SCRIPT_V2`, `VETO_U_NHL_SCRIPT` |

### 3.2 Exact feature definitions and thresholds

| Feature | Definition | Use |
|---|---|---|
| `m_place` | `(bid + ask)/2` from the fresh pregame quote; `p_leg` defaults to this | Probability baseline; quote EV is not a selector |
| `p_leg` | Calibrated model probability if promoted, otherwise `m_place`; never ask alone, never a box-score quantile | Inclusion floor and ranking; no news/timing/width/steam multiplier |
| `ask`, `fee`, `cost` | `cost = ask + 0.07*ask*(1-ask)` per contract | Report and audit arithmetic only |
| `cal_edge` | Mean `(hit - p_leg)` by sport, split, archetype and band; larger game/date clustered SE | True hit calibration gate |
| `Brier` | `mean((p_leg - hit)^2)` | Calibration scoring; report N, games, dates |
| `width_c` | `100*(ask-bid)`; `width<=3c` is a tie-break/telemetry flag when mids are within 0.5c | Execution telemetry; not a probability adjustment |
| `sharp_p` / `sharp_p_fit` | Production book-implied leg probability and shadow fitted-SD version; CLA-768 fitted NBA SDs: margin 14.56, team total 11.56, total 17.96 | Shadow comparison only; `p_count` remains Kalshi mid |
| `sharp_age_min`, `sharp_books` | Feed age in minutes and contributing book count | `SHARP_STALE` if >20m or missing; `SHARP_THIN` if <3 books; both flags, not price adjustments |
| `steam_c` | Main-line move since last Kalshi read (NBA total 2.0+, NHL/MLB 0.5+, NFL/NCAAF 1.5+, spread 1.0+) | If Kalshi mid has not moved >=2c, mark `REQUOTE_STEAM`, refetch Kalshi; never block/boost on move alone |
| `protected_star_floor` | `leg_type == player_yes` and `side == yes`; live ask >=96c and `*PROT`; `p_leg >= ladder_floor` | Protected anchor leg |
| `extreme_tail_total_booster` | `leg_type == game_total`, `stat_family == Total`, pregame; `p_leg >= ladder_floor` (local high-price proxy ask >=92-93c) | Independent game booster |
| `extreme_tail_spread_booster` | `leg_type == game_team`, `stat_family == Spread`, pregame; `p_leg >= ladder_floor` | Independent game booster |
| `right_tail_breakout` | Sub-85c future leg; local 85-90c proxy only. Shadow entry requires `p_cal >= 0.70`, >=100 prior training legs, positive calibration and `t_cal >= 1.645` | Multiplier accelerator, capped; not live from this pass |
| `age_sec` / `book_age_s` | Live quote/book-read age | `<=60s` hard at RFQ/submit |
| `cap_player`, `cap_game`, `cap_slate` | USD exposure caps | See §3.4 |

### 3.3 Kalshi protected combo ladder rules

Every Kalshi combo keeps **Protected Picks enabled**, every YES player prop keeps `*PROT` and >=96c, stakes are plain USD, and auto cash-out stays OFF.

| Ladder target | Min `p_leg` for star floors/boosters | Max legs/game | Max player legs | Protected star-floor share | Booster / breakout cap | Native status |
|---|---:|---:|---:|---:|---|---|
| **100x** | 0.90 | 3 | 1 | >=40% of legs at or above floor | Boosters <=40%; breakouts <=40% and <=9 legs | Shadow only |
| **250x** | 0.90 | 3 | 1 | >=40% | Same caps | Shadow only |
| **500x** | 0.91 | 3 | 1 | >=40% | Same caps | Only after Blaine request |
| **1000x** | 0.92 | 3 | 1 | >=40% | Same caps | Only after Blaine request |

- **Floor and ladder math:** with N legs and target T, average ask must satisfy `avg_ask <= T^(-1/N)`. At 35 legs, ceilings are 100x `<=0.8767`, 250x `<=0.8541`, 500x `<=0.8373`, 1000x `<=0.8209`; at 30 legs they are `0.8577 / 0.8319 / 0.8129 / 0.7943`. These are gross arithmetic ceilings; CLA-728/777 markup and fees compress realized multiples.
- **Combo multiplier efficiency:** a gross target is not an edge. Do not add below-floor legs, duplicate players or cheaper correlated legs merely to hit a multiple. If the requested rung cannot be filled with eligible independent legs, return `LADDER_INFEASIBLE` and report the reachable rung.
- **Protected star floors:** one anchor per player; never stack same-player nested lines or different stat families as independent legs (prior local rho NBA 0.455 nested, NFL 0.548, NBA different-stat 0.137). If a safer ceiling rung is at its exposure cap, **switch to a different player at the same rung**; never drop to a tighter rung and never relax the floor.
- **Independent extreme-tail boosters:** cross-game boosters are the default. Enforce max 3 legs/game and one Total plus one Spread market per game; no same-game Total+Spread pair except shadow when prior real-quote pair R is 0.80-1.25 with >=100 pairs / 20 games / 10 dates, and never both sides of one market. New cross-game pair evidence here shows no harmful positive clustering, so independence is supported; do not multiply `p_leg` upward for it.
- **Right-tail breakouts:** no live sub-85c breakout is authorized by this extract. The local 85-90c game-market proxy failed training in NCAAB and NCAAF. Any future sub-85c breakout needs a calibrated `p_cal >= 0.70`, >=100 prior settled legs with positive calibration and `t_cal >=1.645` before shadow entry, <=9 legs and <=40% of a combo, and the forward gate in §7.
- **Structural pair vetoes (inherited CLA-782/814, shadow until Blaine approves):** NFL same-team QB pass (`PASSYDS`, `PASSCOMP`, `PASSTDS`) vs receiver (`REC`, `RECYDS`) opposite directions -> veto pair, keep higher `p_leg` leg; RB x WR exempt; same-direction QB x WR stack capped at 2. NHL same-team YES points floor vs different-skater NO points ceiling -> veto, keep higher `p_leg`. Refill only with another same-sport leg at `p_leg >= min(p_a,p_b)` and same/safer rung; otherwise skip rather than importing a weaker leg.
- **Multiplicity / ticket reuse:** max 2 tickets per leg (`MAX_TICKETS_PER_LEG=2`); legs used on 2 tickets are skipped for a third. One anchor per player, one booster per game not on an anchor's player.

### 3.4 Exposure caps and same-rung substitution

| Platform | Player cap | Game cap | Slate cap | Refill rule |
|---|---:|---:|---:|---|
| Kalshi | **$50/player** | **$100/game** | **$250/slate** | If safer rung at cap: switch to a different eligible player at the **same rung and stake**; alias may change, rung may not |
| Dabble | **$25/player** | **$50/game** | **$100/slate** | Same-rung player substitution only; never fill the 16th spot with a weaker leg |

- `route_exposure` returns `SUBSTITUTE_SAME_RUNG` with `rung_changed=false`, `do_not_drop_rung=true` when a same-rung candidate fits. If no same-rung candidate fits, it returns `VETO_EXPOSURE_CAP_NO_SUBSTITUTE`; **never move to a tighter/lower-probability rung to stay under cap**.
- Stakes are plain USD with at most 2 decimals. Worked example: Player A has `$40.00` exposure; a `$15.00` 500x stake would reach `$55.00 > $50.00`. Candidate C (same sport, same 500x rung, `$15.00`, `p_cal 0.95`, `$0` exposure) is selected; C ends at `$15.00`, `rung_changed=false`. If only a 1000x candidate exists, the router returns `VETO_EXPOSURE_CAP_NO_SUBSTITUTE` and `do_not_drop_rung=true`.

### 3.5 Live sharp gate and translator spec (CLA-768 integration)

The probability that counts toward ladder math is always the **Kalshi mid at submit** (`p_count = mid`). Sharp, injury and steam feeds only decide eligibility/requote, never a probability uplift.

| Stage | Rule |
|---|---|
| S0 build | Price every leg at mid; store `sharp_p` and shadow `sharp_p_fit` with fitted SDs. NBA fitted values from CLA-768: margin `14.56`, team total `11.56`, total `17.96`; production currently 12.0, 12.7, 18.0. Do not edit production from this report. |
| S1 freshness | `SHARP_STALE` if age >20 min or missing; `SHARP_THIN` if books <3. Both are **flags, not blocks**; S3 tripwire is disabled while either flag is set. |
| S2 class blocks | Block NCAAB, NHL puck-line NO, `*PROT` YES under 96c, unprotected YES props, live player NO ceilings; enforce one anchor/player, one booster/game not on anchor's player. |
| S3 steam tripwire | On feed poll and submit, if main line moved beyond sport threshold and Kalshi mid has not moved >=2c, mark `REQUOTE_STEAM` and refetch Kalshi; **never block or boost on the move itself**. |
| S4 injury window | NBA official report/final 30m, NHL goalie confirmation ~2:30 PM PT, NFL inactives T-90m; stale injury stamp -> `REQUOTE_INJURY`; `*PROT` anchors require fresh `injury_status`. |
| S5 NHL totals | Both goalies confirmed before an NHL total booster counts. |
| S6 in-game | Block every booster/leg once game started; all live phase blocked. |
| S7 submit | Fresh Kalshi GET for every leg; width <=4c else `REQUOTE_WIDTH`; `p_count=mid`. |
| S8 stage L | `max_mult = 1 / prod(p_count of KEEP anchors+boosters)`; if below requested rung, `LADDER_INFEASIBLE` and report reachable rung. |
| S9 post-mortem | Append outcome, `p_count`, `sharp_p`, `sharp_p_fit`, steam, lead, flags and first block reason. |

**Translator ruling from this pass:** the CLA-768 per-market SD fix remains a shadow calibration repair (margin/team-total/total), not an edge. A generic sport-level logistic recalibration of Kalshi mid is **rejected**: NFL/NCAAB Brier improvements were 0.000009/0.000007 and NCAAF worsened by 0.000791 (calibration -2.81pp, t -5.19); NBA/NHL had no train rows. No `p_leg` is changed by any rule tested here.

### 3.6 Dabble 16-leg slip rules

- **Exactly 16 legs, always.** A vetoed, injured, capped or unavailable leg is replaced by a same-sport eligible leg; never submit 15 and never add a 17th. If no eligible replacement exists, skip the slip.
- Per slip: max **3 legs/game** (tested stricter max1 and max2 rules; neither promoted), max **1/player**, max **2/team**, max **2 correlated same-team stacks**; no duplicate player/exposure, no opposite sides of one market, no duplicate game Total/Spread market.
- Pregame only; no NCAAB live slips; NHL slips finalize after the ~2:30 PM PT goalie/injury report; injury swap changes player, not rung.
- Flat USD stake per slip (illustrative `$5.00`); positive USD <=2 decimals; auto cash-out OFF. Product-of-mids is not a promise of payout; record joint all-hit, product-mid calibration and Brier, not quote EV alone.
- Width `>3c` is `MARKUP_WIDE` telemetry and a tie-break only, not a blanket veto or probability haircut. New evidence: narrower booster quotes had slightly less-negative ROI in some cells but did not create a stable edge, so do not drop a leg solely for width when a same-or-better replacement is unavailable.
- Structural pair vetoes U-NFL-SCRIPT v2 and U-NHL-SCRIPT apply to slips exactly as on Kalshi; referee/teammate stacks count against stack caps.

## 4. Empirical results

### 4.1 Variant accounting

- **New variants:** 96, IDs **V4497-V4592**, 16 per sport; **288 ledger rows** in `variant_ledger.csv`.
- **Cumulative:** prior global index 4,496 -> **4,592**; global two-sided Bonferroni z **4.399**. Prior strict NCAAB-specific count 920 -> **936** (all sports separately).
- **Verdicts:** 4 KILL, 80 UNTESTABLE, 12 diagnostic only. No NOMINATE.

### 4.2 High-price depth and right-tail proxies

All cells show `legs/games/dates; hit% vs mid%, calibration pp; Brier; ROI after ask+fee; clustered t_cal`. Blank cells are empty; `train` floor for an actionable rule is n>=100, games>=30, dates>=10.

| Rule (sport) | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| **NCAAB ML>=93c** | 502/298/101; 94.62 vs 93.32; +1.30pp; Brier .0510; ROI +0.25%; t 0.89 | 144/77/24; 97.22 vs 93.57; +3.65pp; .0284; ROI +2.90%; t 1.87 | 25/25/11; 88.00 vs 93.42; -5.42pp; .1080; ROI -6.70%; t -0.82 | **KILL** |
| NCAAB Total>=93c | 10/10/8; 60.00 vs 72.55; -12.55pp; .2825; ROI -36.75% | 2,124/1,055/28; 91.53 vs 90.55; +0.98pp; .0818; ROI -3.03%; t 1.10 | 1,143/629/19; 92.91 vs 92.09; +0.82pp; .0663; ROI -1.43%; t 0.92 | UNTESTABLE |
| NCAAB Spread>=93c | 27/24/15; 77.78 vs 72.04; +5.74pp; .1251; ROI -17.66% | 1,170/822/28; 91.54 vs 91.09; +0.45pp; .0810; ROI -3.17%; t 0.45 | 840/562/19; 92.14 vs 92.63; -0.49pp; .0700; ROI -2.47%; t -0.53 | UNTESTABLE |
| NCAAF Total>=93c | 29/29/10; 96.55 vs 93.03; +3.52pp; .0350; ROI +2.15%; t 0.95 | 1,135/744/42; 90.93 vs 89.15; +1.77pp; .0820; ROI -3.69%; t 1.87 | 0 | UNTESTABLE |
| NCAAF Spread>=93c | 52/52/10; 94.23 vs 90.31; +3.92pp; .0503; ROI +0.36%; t 1.11 | 1,591/788/43; 92.08 vs 91.00; +1.08pp; .0724; ROI -2.41%; t 1.22 | 0 | UNTESTABLE |
| NBA Total>=93c | 0 | 939/248/33; 92.23 vs 92.86; -0.63pp; .0715; ROI -2.28%; t -0.50 | 577/145/22; 93.59 vs 93.21; +0.38pp; .0601; ROI -0.92%; t 0.21 | UNTESTABLE (no train) |
| NBA Spread>=93c | 0 | 730/248/33; 90.27 vs 93.13; -2.85pp; .0884; ROI -4.40%; t -1.89 | 553/144/22; 91.32 vs 93.40; -2.08pp; .0795; ROI -3.42%; t -1.18 | UNTESTABLE (no train) |
| NHL Total>=93c | 0 | 116/116/29; 93.10 vs 92.78; +0.32pp; .0645; ROI -0.98%; t 0.13 | 68/68/19; 88.24 vs 93.01; -4.77pp; .1061; ROI -6.15%; t -1.21 | UNTESTABLE (no train) |
| **NCAAB right-tail game 85-90c** | 202/193/42; 80.20 vs 76.31; +3.88pp; .1618; ROI -8.26%; t 1.40 | 3,450/1,157/28; 84.64 vs 85.25; -0.61pp; .1288; ROI -3.68%; t -0.85 | 2,126/714/19; 86.45 vs 85.70; +0.75pp; .1172; ROI -1.63%; t 0.95 | **KILL** |
| **NCAAF right-tail game 85-90c** | 143/130/12; 85.31 vs 84.50; +0.81pp; .1226; ROI -2.91%; t 0.18 | 4,513/931/43; 84.27 vs 84.87; -0.61pp; .1318; ROI -4.11%; t -0.94 | 0 | **KILL** |
| NBA right-tail game 85-90c | 0 | 1,684/248/33; 85.33 vs 86.12; -0.78pp; .1253; ROI -2.85%; t -0.75 | 998/144/22; 86.07 vs 86.32; -0.24pp; .1196; ROI -2.09%; t -0.18 | UNTESTABLE (no train) |

- **Protected star floor depth:** local `player_yes` rows exist only in NBA/NFL/NHL (6,105 / 5,407 / 1,059), not NCAAB/NCAAF; NBA/NHL have zero train. NFL `player_yes>=93c` train n=1, test 24 legs (91.67% vs 93.35% mid, -1.69pp); `>=94c` train 0, test 18 (94.44% vs 93.69%, +0.75pp). These are far below sample floor. NBA holdout 93c/94c: 383 / 237 legs; 93c calibration -1.36pp, ROI -3.11%; 94c +0.36pp, ROI -1.23% (t 0.22). No live *PROT 96c+ test is possible from this extract; floor remains a payload guard.
- **NCAAB moneyline is the only new high-price cell with train n>=100, and it fails train t and holdout.** That is a KILL, not a nomination. NCAAB/NCAAF `>=93c` game boosters have encouraging point calibration in test/holdout but fail sample/holdout gates and lose after fees.

### 4.3 Booster sharp-gate proxies (not sharp-book fields)

| Sport / proxy | Train | Test | Holdout | Verdict |
|---|---|---|---|---|
| NCAAB quote<=120m | 51/48/26; 74.51 vs 74.20; +0.31pp; ROI -20.74%; t 0.06 | 3,961/1,151/28; 91.16 vs 91.22; -0.06pp; ROI -3.02%; t -0.11 | 2,353/642/17; 92.27 vs 92.16; +0.11pp; ROI -1.75%; t 0.17 | UNTESTABLE |
| NCAAB quote>120m | 0 | 222/164/23; 94.14 vs 78.51; +15.64pp; ROI -0.53%; t 2.75 | 230/79/6; 93.48 vs 89.55; +3.93pp; ROI -0.70%; t 2.07 | UNTESTABLE (no train) |
| NCAAB width<=2c | 1/1/1 | 1,086/566/26; 93.09 vs 92.62; +0.47pp; ROI -0.87%; t 0.52 | 1,534/580/17; 91.85 vs 92.66; -0.81pp; ROI -2.19%; t -0.78 | UNTESTABLE |
| NCAAB width>2c | 50/47/26; 74.00 vs 73.86; +0.14pp; ROI -21.31%; t 0.03 | 3,097/1,072/28; 90.70 vs 89.82; +0.88pp; ROI -3.59%; t 1.17 | 1,049/509/19; 93.14 vs 90.85; +2.28pp; ROI -0.87%; t 2.56 | UNTESTABLE |
| **NCAAF quote<=120m** | 130/123/14; 94.62 vs 90.80; +3.82pp; .0513; ROI +1.19%; t 1.53 | 3,625/927/43; 91.01 vs 90.21; +0.79pp; .0810; ROI -3.04%; t 1.30 | 0 | **KILL** |
| NCAAF quote>120m | 15/8/3; 60.00 vs 55.50; +4.50pp; ROI -35.23% | 98/75/8; 88.78 vs 85.52; +3.26pp; ROI -6.06%; t 1.03 | 0 | UNTESTABLE |
| NCAAF width<=2c | 87/82/13; 94.25 vs 92.44; +1.82pp; ROI +0.84%; t 0.59 | 2,185/556/43; 92.59 vs 92.65; -0.07pp; ROI -1.22%; t -0.08 | 0 | UNTESTABLE |
| NCAAF width>2c | 58/49/8; 86.21 vs 79.21; +7.00pp; ROI -7.63%; t 3.61 | 1,538/487/18; 88.62 vs 86.45; +2.17pp; ROI -5.81%; t 2.03 | 0 | UNTESTABLE |
| NCAAB booster ask+1c stress | 51 legs; mean ask .9459; ROI -21.52% | 4,183 legs; mean ask .9462; ROI -3.84% | 2,583 legs; mean ask .9450; ROI -2.63% | diagnostic only |
| NCAAF booster ask+1c stress | 145 legs; mean ask .9395; ROI -3.51% | 3,723 legs; mean ask .9445; ROI -4.08% | 0 | diagnostic only |
| NBA booster<=120m / >120m | 0 | test 1,734 legs -0.83pp /391 legs -2.37pp | holdout 1,238 -0.65pp /156 +0.00pp | UNTESTABLE (no train) |
| NHL booster<=120m / >120m | 0 | test 162 legs +1.63pp /49 legs -2.57pp | holdout 123 -3.09pp /0 | UNTESTABLE (no train) |

**Reading:** the sharp-gate proxy moves are not stable across sports or splits. NCAAF wide quotes have positive calibration too but ROI is negative because ask is far above mid. Quote timing and width are warning/requote cues, not p_leg multipliers; the `+1c` stress is negative in every populated test/holdout cell and reinforces execution conservatism. None of this authorizes dropping CLA-768's stale/thin flags or S3 tripwire.

### 4.4 Dabble 16-leg and booster sleeve results

Each cell: `slips; all-hit% vs product-mid%; calibration pp; Brier`. All rules are **UNTESTABLE** under the train floor (<100 train slips, <30 dates). Exact-16/8 and caps are enforced; overlapping dates are not independent live entries.

| Sport / rule | Train | Test | Holdout |
|---|---|---|---|
| NCAAB max1/game exact16 | 18; 33.33 vs 17.09; +16.24pp; .2329 | 26; 38.46 vs 35.21; +3.25pp; .2451 | 14; 28.57 vs 36.88; -8.31pp; .2054 |
| NCAAB max2/game <=4 below90c | 11; 36.36 vs 18.95; +17.41pp; .2367 | 27; 37.04 vs 35.14; +1.90pp; .2340 | 19; 21.05 vs 36.38; -15.33pp; .1852 |
| NCAAB cross-game boosters exact16 | 4; 0.00 vs 4.95; -4.95pp; .0045 | 26; 42.31 vs 34.61; +7.69pp; .2576 | 14; 28.57 vs 36.78; -8.21pp; .2055 |
| NCAAB booster sleeve 8 | 14; 21.43 vs 12.82; +8.61pp; .1398 | 27; 59.26 vs 59.90; -0.64pp; .2497 | 19; 47.37 vs 61.48; -14.11pp; .2555 |
| NBA max2/game <=4 below90c | 0 | 16; 25.00 vs 37.31; -12.31pp; .2025 | 9; 22.22 vs 38.97; -16.74pp; .1949 |
| NBA booster sleeve 8 | 0 | 16; 43.75 vs 62.23; -18.48pp; .2783 | 9; 77.78 vs 62.76; +15.02pp; .1913 |
| NHL max2/game <=4 below90c | 0 | 13; 15.38 vs 23.35; -7.97pp; .1433 | 8; 25.00 vs 30.56; -5.56pp; .1886 |
| NHL booster sleeve 8 | 0 | 13; 38.46 vs 54.13; -15.67pp; .2696 | 10; 40.00 vs 53.91; -13.91pp; .2568 |
| NFL max2/game <=4 below90c | 0 | 0 | 2; 50.00 vs 38.97; +11.03pp; .2663 |
| NFL booster sleeve 8 | 0 | 0 | 2; 50.00 vs 63.60; -13.60pp; .2685 |
| NCAAF max1/game exact16 | 5; 20.00 vs 32.59; -12.59pp; .1727 | 8; 50.00 vs 40.34; +9.66pp; .2604 | 0 |
| NCAAF max2/game <=4 below90c | 6; 16.67 vs 27.46; -10.79pp; .1453 | 10; 50.00 vs 39.53; +10.47pp; .2588 | 0 |
| NCAAF cross-game boosters exact16 | 5; 60.00 vs 27.67; +32.33pp; .3144 | 8; 50.00 vs 40.32; +9.68pp; .2607 | 0 |
| NCAAF booster sleeve 8 | 6; 50.00 vs 47.53; +2.47pp; .1822 | 10; 60.00 vs 63.14; -3.14pp; .2369 | 0 |
| NBA/NHL max1/game and boosters exact16 | 0 | 0 | 0 |
| NFL max1/game and boosters exact16 | 0 | 0 | 0 |
| MLB all rules | 0 | 0 | 0 |

**Reading:** smaller, stricter slips produce usable samples only in NCAAB/NCAAF and still miss train floors. Signs flip between test and holdout (NCAAB max2 +17.41pp train / +1.90pp test / -15.33pp holdout; sleeve8 +8.61pp / -0.64pp / -14.11pp). This matches CLA-814/822: product-of-mid is not a reliable 16-leg accuracy guarantee, and no slip rule is promotable. Keep exact-16, independence caps and no-padding rules hard.

### 4.5 Cross-game extreme-tail booster pair independence

Deterministic one-to-one pairing of primary booster exposures within each date, different games only; >=0.90 ask; date-clustered SE. R = joint misses / expected independent misses; R<1 is conservative; rho is residual correlation.

| Sport / split | Pairs / games / dates | Joint / expected misses | R (SE) | rho (SE) | Label |
|---|---|---|---|---|---|
| NCAAB train | 93 / 90 / 24 | 2 / 5.39 | 0.371 (0.256) | -0.158 (0.112) | UNTESTABLE (pairs <100) |
| NCAAB test | 3,516 / 1,165 / 27 | 20 / 30.63 | 0.653 (0.163) | -0.0353 (0.0184) | NEGATIVE CORRELATION (CONSERVATIVE) |
| NCAAB holdout | 2,204 / 724 / 19 | 16 / 14.68 | 1.090 (0.295) | -0.0089 (0.0251) | NEAR INDEPENDENT |
| NHL test | 313 / 229 / 30 | 0 / 2.23 | 0.000 (0.000) | -0.1002 (0.0373) | NEGATIVE CORRELATION (CONSERVATIVE) |
| NHL holdout | 200 / 139 / 19 | 1 / 1.41 | 0.711 (0.732) | -0.0637 (0.0530) | INCONCLUSIVE |
| NCAAF train | 246 / 208 / 11 | 1 / 5.40 | 0.185 (0.096) | -0.0449 (0.0300) | INCONCLUSIVE |
| NCAAF test | 2,506 / 937 / 38 | 17 / 23.96 | 0.710 (0.226) | -0.0199 (0.0224) | INCONCLUSIVE |
| NBA test / holdout | 745 / 247 / 32; 422 / 144 / 21 | 4 / 2.99; 0 / 1.55 | 1.337 (0.645); 0.000 (0.000) | -0.0253 (0.0381); -0.0154 (0.0142) | INCONCLUSIVE |
| NFL holdout | 95 / 32 / 5 | 0 / 0.40 | 0.000 (0.000) | -0.0134 (0.0398) | UNTESTABLE (pairs<100) |

**Reading:** no testable cell shows positive clustering above independent expectation; NCAAB/NHL test cells are negatively correlated (conservative), NCAAB holdout is near independent. Keep cross-game boosters as the default and do not claim an independence uplift. Same-game Total x Spread remains governed by CLA-814's R 0.80-1.25 rule with sample floors.

### 4.6 Translator and price-band calibration

**Walk-forward logistic recalibration** of `mid` only, fitted on train rows (`p=sigmoid(a*logit(mid)+b)`, L2 shrink to (1,0), train only, test/holdout chronological):

| Sport | Train fit n / a / b | Test N; hit vs mid; Brier mid -> model (improvement) | Holdout N; Brier mid -> model (improvement) |
|---|---:|---|---|
| NFL | 402; 1.0272 / 0.0570 | 5,005; 90.31 vs 89.84; .086883 -> .086874 (+.000009) | 503; 90.66 vs 89.86; .083582 -> .083540 (+.000042) |
| NCAAB | 2,004; 1.0057 / 0.0353 | 9,644; 88.37 vs 88.30; .102489 -> .102482 (+.000007) | 5,830; 89.25 vs 89.12; .094957 -> .094956 (+.000001) |
| NCAAF | 523; 0.9981 / 0.2743 | 10,293; 87.28 vs 87.45; .109341 -> .110132 (-.000791) | 0 |
| NBA/NHL/MLB | no train fit | untestable | untestable |

For NFL/NCAAB the Brier change is negligible and model calibration residual is small/negative (NFL test calibration model -0.53pp, t -0.71; NCAAB -0.39pp, t -0.76). NCAAF recalibration is badly miscalibrated (model -2.81pp, t -5.19) because the train price/market mix differs from test. **Do not adopt a blanket mid logistic.** The CLA-768 SD-specific `sharp_p_fit` remains the only translator change to shadow-test.

**Price-band calibration** (hit vs mid, pp) for the highest band 93-95c and range context:

| Sport / split | 85-88c cal (n) | 88-91c cal (n) | 91-93c cal (n) | 93-95c cal (n) | 93-95c Brier |
|---|---|---|---|---|---|
| NBA test | -0.45 (992) | -0.69 (1,111) | -0.56 (885) | -1.60 (1,669) | .0789 |
| NBA holdout | +0.21 (2,214) | +1.00 (2,481) | +0.38 (1,664) | -0.42 (2,599) | .0692 |
| NFL train | +1.41 (82) | +4.04 (91) | -5.68 (67) | +1.82 (162) | .0473 |
| NFL test | +0.97 (1,083) | +0.48 (1,203) | +0.49 (992) | +0.12 (1,727) | .0622 |
| NFL holdout | +0.39 (121) | +0.47 (117) | +0.92 (111) | +1.27 (154) | .0495 |
| NHL test | +1.42 (226) | +2.72 (210) | +0.03 (132) | +1.24 (134) | .0565 |
| NHL holdout | +2.17 (434) | -1.55 (420) | +1.61 (297) | -2.54 (350) | .0885 |
| NCAAB train | -2.02 (594) | +0.98 (551) | +2.89 (320) | +1.27 (539) | .0590 |
| NCAAB test | -0.35 (2,063) | -1.02 (2,346) | +0.34 (1,797) | +0.91 (3,438) | .0793 |
| NCAAB holdout | -0.13 (1,248) | +0.50 (1,411) | -0.17 (1,163) | +0.19 (2,008) | .0684 |
| NCAAF train | +0.47 (110) | +1.08 (137) | +5.13 (145) | +3.26 (131) | .0429 |
| NCAAF test | +0.17 (2,662) | -1.63 (2,880) | -0.66 (1,956) | +1.36 (2,795) | .0759 |
| MLB | empty | empty | empty | empty | n/a |

**Reading:** 93-95c is close to mid in large NCAAB/NFL samples but drifts negative in NBA test (-1.60pp) and NHL holdout (-2.54pp); no stable price-band rule passes all splits. Use mid as the default probability; only CLA-768's structural SD correction is worth shadowing.

### 4.7 Historical rulebook-constrained ladder feasibility

Per sport-date greedy best-price ceiling: eligible legs are player YES and game Total/Spread 85-95c, deduped to lowest ask per exposure; constraints max 35 legs, max 3/game, max 1 player leg/player, max one Total and one Spread per game; breakouts (85-90c) capped at <=9 and <=40% of the combo. This is an upper bound (best prices, no sharp/fill/liquidity filter, no probability floor beyond 85-95c).

| Sport | Dates with candidates (train/test/holdout/all) | All: median legs | All: median / p90 / max max_mult | Max mult test / holdout | Dates reaching 100x |
|---|---:|---:|---:|---:|---:|
| NBA | 0 / 33 / 22 / 55 | 15 | 2.869 / 17.535 / **66.823x** | 7.081 / 66.823 | **0 / 55** |
| NFL | 1 / 25 / 12 / 38 | 3 | 1.436 / 4.545 / **6.740x** | 6.740 / 6.002 | **0 / 38** |
| NHL | 0 / 32 / 19 / 51 | 11 | 3.142 / 8.510 / **16.877x** | 16.877 / 13.354 | **0 / 51** |
| NCAAB | 34 / 28 / 19 / 81 | 30 | 12.733 / 41.520 / **63.109x** | 63.109 / 46.524 | **0 / 81** |
| NCAAF | 14 / 43 / 0 / 57 | 6 | 1.689 / 54.396 / **63.231x** | 63.231 / n/a | **0 / 57** |
| MLB | 0 / 0 / 0 / 0 | n/a | n/a | n/a | 0 |

**Reading:** even with the most favorable local prices and the full 35-leg/breakout cap, no sport-date reaches 100x, 250x, 500x or 1000x. The global maximum is 66.823x (NBA, 35 legs, 14 breakouts / 40% share). This confirms CLA-768's `LADDER_INFEASIBLE` pool result and CLA-814/822's multiplier-inefficiency finding: supply of calibrated lower-priced breakouts (true sub-85c) is the binding constraint, not quote selection.

## 5. Worked examples (illustrative arithmetic)

1. **Sharp gate and stage L fixture (from `prototype_examples`).** A pregame NBA team-total booster has bid 0.94 / ask 0.96, mid 0.95, `sharp_p=0.93`, `sharp_p_fit=0.94`, `sharp_age_min=24`, `sharp_books=5`, source `derived_team_total`. It gets flags `SHARP_STALE` and `SHARP_FIXED_SD_MODEL`; `decision=KEEP` because flags do not block, but `steam_tripwire_active=false` while stale. A second NBA spread booster has bid 0.91 / ask 0.93, `sharp_books=2`, source `ml_margin_model`: flags `SHARP_THIN` and `SHARP_FIXED_SD_MODEL`, `decision=KEEP`, tripwire inactive. An NCAAB spread at 0.91/0.93 is `BLOCK_NCAAB`. The two KEEP boosters have mid probabilities 0.95 and 0.92; max fair multiple = `1/(0.95*0.92) = 1.14x`, so a 100x request returns `LADDER_INFEASIBLE`. No sharp flag changed `p_count=mid`.
2. **Exposure-cap same-rung substitution.** Player A already has `$40.00` exposure; a `$15.00` 500x stake would total `$55.00`, over the Kalshi `$50/player` cap. Same-rung candidates: B (500x, p_cal .94, existing $10) and C (500x, p_cal .95, existing $0) fit; D is 1000x. Router selects **C at 500x**, `rung_changed=false`, `do_not_drop_rung=true`, exposure after `$15.00`. If only D exists, return `VETO_EXPOSURE_CAP_NO_SUBSTITUTE`; do not move to 1000x/tighter rung.
3. **Kalshi multiplier efficiency and dollars.** Gross multiple is `prod(1/ask)`. At 35 legs, average ask must be `<=0.8767` for 100x, `<=0.8541` for 250x, `<=0.8373` for 500x, `<=0.8209` for 1000x. At the historical measured ceiling of **66.823x** a `$5.00` stake pays `$334.12` gross before fees/taxes, and cannot pay the `$500.00` gross needed for 100x; 1000x is far out of reach. Even the illustrative 30-leg all-0.85 ticket (gross `131.05x`) pays `$655.25` on `$5.00` gross but loses after realized markup/fees according to CLA-822's shadow model; gross multiple is not positive EV.
4. **Dabble 16-leg accuracy.** With 16 independent legs at `p_leg=0.90`, all-hit probability is `0.90^16 = 0.18530` (**18.53%**). At `$5.00` flat stake, this is an 18.53% hit illustration, not a payout or EV claim. Three same-team stacks with R=1.60 raise all-hit to about 18.87%; three opposite-direction R=0.30 pairs lower it to about 18.15%. Replace vetoed legs; never submit 15 or pad with a below-floor leg. New NCAAB max2 slips show +17.41pp train but -15.33pp holdout, a reminder not to trust small-slip product-mid calibration.
5. **Booster execution stress.** NCAAB `>=92c` booster selected on the best quote has mean ask 0.9359 in train (51 legs); entering one cent higher raises mean ask to 0.9459 and cuts ROI from -20.74% to -21.52% (test -3.02% -> -3.84%; holdout -1.75% -> -2.63%). A stale/wide quote can erase any thin calibration edge; requote, do not adjust `p_leg`.

## 6. Shadow output schema, pre-bet checks and post-mortem auditing

One JSON row per leg or ticket/slip with `action="log_only"` and `shadow_stake_usd=0.0` until Blaine approves promotion. Required top-level fields are in `SHADOW_SCHEMA_FIELDS` in `analyze.py`:

```json
{
  "schema_version": "cla825.leg_rules.v1",
  "as_of_utc": 1798567200,
  "run_id": "string",
  "slate_date": "YYYY-MM-DD",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "platform": "kalshi|dabble",
  "ticket_id": "string",
  "stake_usd": 5.0,
  "protected_picks_enabled": true,
  "auto_cashout_off": true,
  "target_mult": 100,
  "live_share": 0.0,
  "sharp_gate": {
    "p_count": 0.94, "p_leg": 0.94, "sharp_p": 0.93, "sharp_p_fit": 0.95,
    "sharp_age_min": 7.7, "sharp_books": 4, "sharp_source": "odds_api_derived_team_total",
    "steam_c": 0.0, "steam_tripwire_active": true,
    "blocks": [], "flags": ["SHARP_FIXED_SD_MODEL"], "decision": "KEEP"
  },
  "translator": {"name": "cla768_shadow_sd_fit", "fit_date": "2026-09-30",
                 "sd_margin": 14.56, "sd_team_total": 11.56, "sd_total": 17.96},
  "legs": [
    {"leg_id": "string", "ticker": "KX...", "side": "yes",
     "is_player_prop": true, "product_code": "KX...-*PROT",
     "stat_family": "PTS", "team": "AAA", "game": "26OCT10AAABBB",
     "player": "P1", "leg_type": "player_yes",
     "bid": 0.94, "ask": 0.96, "mid": 0.95, "width": 0.02,
     "p_leg": 0.95, "inclusion_floor": 0.90,
     "archetype": "protected_star_floor|right_tail_breakout|extreme_tail_total_booster|extreme_tail_spread_booster|other",
     "quote_age_sec": 22, "vetoes": [], "outcome": null}
  ],
  "pair_classes": {"same_team_diff_player": 0, "same_player_nested": 0,
                   "game_total_spread_same": 0, "cross_game_booster_pairs": 0},
  "vetoes": [],
  "max_legs_per_game": 3,
  "exposure_checks": {"player_cap_usd": 50.0, "game_cap_usd": 100.0,
                      "slate_cap_usd": 250.0, "substitutions": [],
                      "rung_changed": false, "do_not_drop_rung": true},
  "ladder": {"target_mult": 100, "avg_ask_ceiling": 0.8767,
             "max_mult_eligible": 66.823, "status": "LADDER_INFEASIBLE"},
  "action": "log_only", "shadow_stake_usd": 0.0,
  "pre_bet_checks": {"guard_errors": [], "book_age_ok": true,
                     "protected_rule_ok": true, "protr_yes_floor_ok": true,
                     "live_phase_blocked": true, "fresh_quote_ok": true},
  "postmortem": {"outcomes": [], "hit_rate": null, "calibration": null,
                 "brier_mid": null, "brier_sharp_fit": null,
                 "veto_false_negatives": 0, "cap_substitutions": 0,
                 "actual_payout_usd": null, "fill_over_fair": null}
}
```

**Pre-bet hard checks:** core-6 single sport; NCAAB/MLB live block; pregame phase; fresh quote <=60s; bid>=0.30; width<=8c; ask 0.80-0.99; Kalshi Protected Picks true; case-sensitive `*PROT` on every YES player prop and ask>=96c; no player NO ceilings live; positive USD <=2 decimals; auto cash-out OFF; Kalshi 1-35 legs; Dabble exactly 16; max 3/game (or declared stricter slip rule), max 1/player, max 1 game Total/Spread market/game, max 2/team, max 2 same-team stacks; structural pair vetoes; ladder floor and average-ask feasibility; exposure caps with same-rung substitution (`rung_changed=false`); never pad/override to a tighter rung.

**Post-mortem (settled outcomes only, never cash-out fields):**
- Grade each leg from `outcome_hit`; log `hit-mid`, Brier, hit rate, calibration and cluster-robust t by sport x archetype x price band x split/date. Keep N, games, dates.
- Compare `sharp_p` vs `sharp_p_fit` on >=300 settled booster legs by type and half; track stale/thin flag false negatives/positives, `REQUOTE_STEAM` miss rates, and whether any sharp gate improved Brier or hit calibration.
- Record pair R/rho and veto outcomes (loss avoided vs winner rejected) separately; log same-game/cross-game booster pairs; never treat overlapping slips as independent.
- Record exact-16 validity, max game/player counts, all-hit 0/1, product-mid prediction and Brier for each slip; log cap substitutions and verify `rung_changed=false`.
- Record fill/fair `>=0.60` absolute floor (never silently relax); log actual fee/payout; track ladder `max_mult_eligible` vs requested rung and whether safer rung at cap switched player.
- Log `live_share=0` pregame; any in-play exception is blocked and shadow-only.

## 7. Promotion criteria, kill rules and multiple testing

Standing forward promotion bar is **t-stat >= 3**; historical exploratory nomination gate is train n>=100, games>=30, dates>=10, positive train calibration with clustered `t_cal>=1.645`, and positive populated test/holdout calibration. No rule met it here, so nothing is promoted.

| Item | Forward promotion requirement | Kill / hold |
|---|---|---|
| High-price depth / star floor / booster rule | Separate per sport and archetype: >=300 settled forward legs across >=30 dates and >=100 games, positive hit-minus-mid calibration with clustered **t>=3**, positive Brier skill vs mid, positive net ROI after ask+fee as secondary | Kill if forward t<0, Brier worse than mid, or two consecutive 4-week windows negative; keep shadow only |
| Sharp freshness/width gate or S3 steam requote | Forward shadow across >=30 slates; promote as requote/telemetry only unless flagged-but-not-requoted legs miss mid at t>=3.0 | Never use as p_leg multiplier; keep stale/thin flags and requote protocol |
| Translator `sharp_p_fit` SD fix | Shadow >=10 slates; on >=300 settled booster legs, `|mean(y - sharp_p_fit)| <=1.5pp` by type and half and better Brier than `sharp_p` | Against blanket Kalshi-mid logistic (negative Brier/calibration); no live switch without Blaine |
| Cross-game booster independence / pair vetoes | No positive clustering forward; same-game Total x Spread only if forward >=100 pairs/20 games/10 dates and R CI includes 1; monitor R/rho every 4 weeks | Log-only if sample floor missed; stop same-game use if forward R<0.8 or >1.25 with CI excluding 1; never add a p_leg uplift |
| Dabble 16-leg slip | Forward shadow >=100 slips across >=30 dates per sport, all-hit calibration positive with t>=3, Brier no worse than product-mid, exact-16/caps audit clean separate by sport; NCAAB excluded from live | Kill if t<0 at >=100 slips or two consecutive 4-week windows negative; never fill to 16 with a below-floor leg |
| Ladder 100x-1000x | Only live RFQ with fill/fair >=60%, actual fee schedule, executable leg prices, forward shadow showing average-ask ceiling and independent pair constraints; supply of calibrated sub-85c breakouts must exist | Do not display as +EV; return LADDER_INFEASIBLE when ceiling is short; never drop to a tighter rung or blocked class |
| Sharp/steam/news integration | Blaine sign-off; shadow rows on >=10 forward slates with no lost compliant supply except intended blocks, same-rung swaps clean, no `rung_changed=true` | No live deployment from research; no probability adjustment from raw news/steam/width |

All 96 new variants (`288` rows) are in `variant_ledger.csv`; cumulative global index is 4,592 and two-sided Bonferroni z is 4.399, so t>=3 remains a practical standing bar but is not by itself multiple-testing proof. Only new unsealed dates after 2026-12-26 with pre-prediction information can count toward forward promotion.

## 8. Verified vs hypothesised and limits

**Verified on local data (synthetic historical research):** SHA-256 and strict per-sport filtering counts (50,022 retained, 0 excluded, 0 ticker mismatches); split boundaries and max date; fee/mid/Brier/ROI and game/date clustered SE; 96 new variants V4497-V4592 and 288 ledger rows; high-price depth 93c/94c cells, right-tail game 85-90c KILLs, booster quote/width/+1c stress cells; four new Dabble/sleeve rules; cross-game booster pair R/rho; chronological logistic translator recalibration and price-band calibration; rulebook-constrained historical ladder ceiling (max 66.823x, zero dates at 100x); prototype guard, sharp gate, exposure router and same-rung substitution.

**Hypothesised / limits:** the local extract contains only Kalshi 85-95c pregame quotes. It has no sharp-book quotes, book timestamps, steam deltas, live phase, commence times, injury snapshots, RFQ fills, actual ticket payouts, cash-out data, or actual parlays/Dabble slips. Historical tickers have no `*PROT` suffix and no row reaches 96c, so `*PROT`/96c enforcement is a payload guard only. NBA/NHL have zero train rows; NFL train has only 402 rows over 2 dates; NCAAF has no December holdout; NCAAB/NCAAF have zero player rows; MLB has zero rows. Player-floor tests are therefore proxies in NBA/NFL/NHL only, not NCAAB/NCAAF. Right-tail tests are 85-90c proxies, not true sub-85c breakouts. Slips overlap dates and are not independent live entries; pair tests are observational high-price cells; logistic recalibration is a simple sport-level L2 model, not production's exact code path. Ladder ceilings are optimistic best-price arithmetic without liquidity/fill/fee/markup modeling, and no historical row was a live ladder ticket. CLA-768 sharp-book results remain prior evidence, not re-run. Nothing here is live approval; Blaine's explicit yes is required for any production change or forward allocation.
