# CLA-655: Live and sharp-market integration, B. Pricing, devigging and execution

**Worker 8, 2026-12-28, research and shadow spec only.** No bets were placed, no RFQs were created or accepted, no production code was edited, no daemons were touched, and nothing was committed. No SQLite database or `-wal`/`-shm` file was opened. Every number comes from inline `jq` passes over sibling extract files dated Dec 26 or earlier. `python3` needed approval in this runner, so the prototype `CLA-655_scripts/cla655_pricing_exec_live_gate.py` was **not executed**. The Dec 27+ holdout stays sealed: no Dec 27+ outcome was read.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section B, items 5–8.

---

## 0. Verdict

| Gap-audit item | Combined with live steam / news / in-game state | Verdict | Effect on the leg |
|---|---|---|---|
| 5. Median-to-mean inversion | In-game tail re-price at halftime (NBA, NCAAB) and the pregame MLB tail formula | **Real skew; in play it is a veto, not a price.** Halftime remaining totals are right-skewed (NBA 0.41, NCAAB 0.27). A symmetric normal therefore over-claims NO Over ceilings relative to YES floors: NCAAB at the 90% rung, 89.1% vs 93.8%, 774 test games. A median shift does not fix it. | Never boost an in-play NO Over from a normal re-price. MLB pregame `normal_tail_under` keeps its −2.3 pp ceiling bias (CLA-191). |
| 6. Recency-of-move book weighting | Kalshi's own mid path, and DK moves on tail totals | **Null.** The walk-forward weight on Kalshi's own move converges to 1.0 (1.18 on Dec 9, 1.01 on Dec 26). Brier gain over the last mid is within ±0.0003 in every sport × move cell. The DK move on tail totals is absorbed by the Kalshi mid (CLA-643). | p_leg = current tight mid. No momentum, reversion or book-weight offset. |
| 7. Maker "optimism tax" / execution | Fill price vs anchor by phase, width, quote age and steam | **The taker spread is small; the combo markup and in-play fills are the large costs.** The leg spread paid is 0.8 pp (about 0.009 log per leg). Legs placed more than 20 minutes into the game filled at a 90.2c ask and hit 79.8% (−10.4 pp, SE 3.9, 84 legs, 16 games). | Block in-play cushion-chasing. Rank on mid, not ask. Ticket efficiency comes from fewer in-play legs and the RFQ accept rule, not from leg devig. |
| 8. Win-chance-point move, no-news attribution | Kalshi and book moves, split by ESPN status news | **Moves pass through, with or without news.** Against-moves without news continue rather than revert (CLA-653: −3.1 pp vs the current mid, SE 2.4). NHL NO-side falls partly revert (+2.5, SE 1.8), but only as a shadow lead. | News is a HOLD/re-quote trigger. A "no-news move" is not a fade signal. |

**Bottom line for winning each leg:** the probability of the leg is the current tight Kalshi mid. This time-of-placement layer adds no lift. Its job is to stop bad prices from being used:
- a stale screen quote;
- a pregame quote used for an in-play leg;
- a live ask that has chased a cushion;
- an empty book;
- a gate that had no data, which must report NOT_EVALUATED rather than pass.

None of the 82 looks in this brief reaches the promotion bar (forward t ≥ 3.0) as an **edge**. One cell reaches |t| ≥ 3, the NCAAB halftime YES-floor under-claim (t 3.5–4.0). It measures the normal model's self-calibration, not an edge against a Kalshi price, and NCAAB is excluded from live tickets.

---

## 1. Scope, data and leakage control

- **Sports.** NBA, NHL and NCAAB carry the leg-level tests (the tracker quotes those). NFL, NCAAF and MLB are covered by citing CLA-191, CLA-594 and CLA-650. Soccer, tennis and UFC are out of scope. NCAAB is reported but kept off live tickets under the standing exclusion.
- **Inputs (all read-only extracts, no database):**

| Extract | Rows used | Window | Content |
|---|---|---|---|
| `CLA-641_scripts/pl_join.jsonl` | 1,807 unique non-NCAAB legs with mid ≥ 0.80 (P1); fill ask ≥ 0.80 (P4) | Dec 1–25 | Placed ticket-legs × the tracker's quote state at placement: minutes to start, quote age, mid, ask, width, mid 60 min earlier, last pregame mid, outcome |
| `CLA-645_scripts/e645.jsonl` | 18,684 legs (P2, P2b) | Dec 3–26 | First and last pre-tip quotes per leg; outcome |
| `CLA-628_scripts/g628_{nba,ncaab}.jsonl` | 344 NBA, 2,233 NCAAB games (P3) | Oct–Dec 26 | First- and second-half points; DraftKings open/close total |

- **Walk-forward.**
  - P2 refits the weight on every test date using only earlier dates (expanding window, 16 test dates).
  - P3 uses a chronological split: NBA train before Dec 1 (210 games) and test after (134); NCAAB train before Dec 5 (1,459) and test after (774).
  - P1 and P4 are descriptive calibration of placed legs against prices known at placement, with no fitted parameter. Every SE is clustered by game.
- **Information timing.** Every price used (mid, ask, mid 60 min earlier, last pregame mid, DK close for the halftime model) existed before the leg's decision time. The halftime model uses only the first-half score and the DK close.

---

## 2. What section B means once a live feed is attached

The gap audit framed items 5–8 as pregame pricing ideas. With The Odds API 5-minute feed, ESPN status news and live game state attached, each one becomes a timing question:

1. **Item 5, median vs mean.**
   - In play, the remaining-period distribution is skewed: blowouts and garbage time add points in NBA and NCAAB, and MLB late-inning crooked numbers do the same.
   - A live re-price that centres a symmetric distribution on the live line therefore puts the wrong mass in each tail.
   - That matters only if we re-price legs ourselves in play. Spec: we do not; in-play legs use the live Kalshi mid or are blocked.
2. **Item 6, recency-of-move weighting.**
   - With a 5-minute book feed, "moved recently" is observable per bookmaker, but only if the per-bookmaker `last_update` is carried through.
   - Today it is not:
     - pool `sharp_age_min` is the cache-file mtime (CLA-635);
     - the Odds API `last_update` used is the poll stamp (CLA-646);
     - the Dec 28 04:31 pool has no book timestamp on any of 171 legs (CLA-643).
   - The Kalshi analogue is testable now, and it is null (P2).
3. **Item 7, execution.**
   - On Kalshi the leg ask is not what we pay: a combo fills at an RFQ maker's quote.
   - The leg ask matters in two places: as a ranking anchor (`leg_rank_p` blends it 50/50), and as the price at which in-play legs get added after their cushion has moved.
   - P1 and P4 measure both.
4. **Item 8, win-chance-point moves.**
   - On a 90c leg a cent is a win-chance point, so the measure is native to Kalshi.
   - Attribution (news or no news) uses ESPN status events.

---

## 3. New measurements

### P1. Execution decomposition on placed legs (non-NCAAB, mid ≥ 0.80, unique leg at its earliest placement)

Shortfall = hit − ask = (hit − mid) − taker tax, where taker tax = ask − mid at placement.

| Cut | n | Games | Hit % | Mid % | Ask % | Tax pp | Hit − mid pp (SE) | Hit − ask pp |
|---|---|---|---|---|---|---|---|---|
| All | 1,807 | 125 | 89.2 | 88.0 | 88.8 | 0.8 | +1.2 (0.8) | +0.4 |
| Pregame 3 h+ | 510 | 43 | 87.8 | 87.4 | 88.1 | 0.8 | +0.5 (1.4) | −0.3 |
| Pregame 1–3 h | 527 | 71 | 90.3 | 88.0 | 88.7 | 0.8 | +2.4 (1.5) | +1.6 |
| Pregame 0–1 h | 621 | 52 | 90.0 | 88.5 | 89.3 | 0.8 | +1.5 (1.2) | +0.7 |
| **In play** | 149 | 22 | 86.6 | 88.5 | 89.4 | 1.0 | **−1.9 (2.5)** | −2.9 |
| Width ≤ 2c | 1,602 | 123 | 89.4 | 88.1 | 88.8 | 0.7 | +1.3 (0.8) | +0.6 |
| Width 3–5c | 193 | 76 | 87.0 | 87.6 | 89.3 | 1.7 | −0.6 (2.7) | −2.3 |
| 60-min move against ≥ 2c | 23 | 17 | 87.0 | 86.3 | 87.4 | 1.1 | +0.7 (8.2) | −0.4 |
| 60-min move with ≥ 2c | 30 | 16 | 93.3 | 87.9 | 89.5 | 1.6 | +5.4 (4.7) | +3.8 |
| No quote 60 min before | 119 | 32 | 85.7 | 88.9 | 89.9 | 1.1 | −3.2 (3.5) | −4.2 |
| Quote age ≤ 15 min | 357 | 78 | 87.7 | 88.1 | 89.0 | 0.9 | −0.4 (2.0) | −1.3 |
| Quote age 61–180 min | 532 | 107 | 90.6 | 87.9 | 88.6 | 0.7 | +2.7 (1.3) | +2.0 |
| In play × tracker age 61–180 | 113 | 20 | 84.1 | 88.5 | 89.5 | 0.9 | −4.5 (3.5) | −5.4 |
| NO side | 1,292 | 125 | 89.9 | 88.1 | 88.9 | 0.8 | +1.9 (1.0) | +1.1 |
| YES side | 515 | 73 | 87.4 | 88.0 | 88.7 | 0.7 | −0.6 (1.5) | −1.3 |

Readings:
- **The taker tax is small.** It is 0.7 pp on tight books and 1.7 pp at 3–5c. That is about ln(88.8/88.0) ≈ 0.009 log per leg, or roughly 0.09 log on a 10-leg ticket, against a constant RFQ maker markup of about 0.40 log per ticket (CLA-470).
- **Pregame placed legs are calibrated to the mid at every lead and quote age.** Quote age is not a loss by itself on tight books (CLA-637 agrees).
- **The tracker never quotes in play.** No in-play leg has a quote younger than 16 minutes, so in-play legs are "priced" by the last pregame quote. The in-play tight-book cell (−5.4, SE 3.1, 113 legs) is a pregame mid applied to a live leg. That is the stale-price failure, not a property of tight books.
- The "no quote 60 min before" cell (−3.2, SE 3.5) matches CLA-650's S650-1 lead (−9.1 on 167 legs). Missing quote history is a re-quote trigger.

### P2. Recency-of-move weight on Kalshi's own path (walk-forward, items 6 and 8)

Model: p = m₀ + w·(m₁ − m₀), with w fitted on earlier dates over legs that moved 2c or more. Both quotes are tight books, last mid 0.80–0.985. There are 13,763 test rows over 16 test dates.

- w path: 1.18 (Dec 9) → 1.13 (Dec 12) → 1.03 (Dec 15) → 1.01 (Dec 19) → **1.01 (Dec 26)**. The fitted weight goes to "use the last mid".

| Sport × move | n | Games | Hit % | First mid | Last mid | Brier last mid | Brier first mid | Brier WF |
|---|---|---|---|---|---|---|---|---|
| NBA fell | 498 | 84 | 83.3 | 88.5 | 85.5 | 0.13556 | 0.13863 | 0.13532 |
| NBA flat | 5,925 | 97 | 88.9 | 88.5 | 88.7 | 0.09620 | 0.09628 | 0.09618 |
| NBA rose | 1,131 | 90 | 86.7 | 84.0 | 88.0 | 0.11214 | 0.11454 | 0.11228 |
| NCAAB fell | 258 | 160 | 81.8 | 88.6 | 85.4 | 0.15079 | 0.15463 | 0.15061 |
| NCAAB flat | 2,722 | 437 | 91.3 | 90.8 | 91.0 | 0.07626 | 0.07649 | 0.07626 |
| NCAAB rose | 2,376 | 405 | 91.1 | 85.8 | 91.5 | 0.07801 | 0.08161 | 0.07815 |
| NHL fell | 154 | 40 | 95.5 | 90.5 | 86.9 | 0.05274 | **0.04725** | 0.05332 |
| NHL flat | 681 | 62 | 89.9 | 88.3 | 88.1 | 0.08982 | 0.08968 | 0.08984 |

Over all dates (P2b), the residual against the last mid with a game-clustered SE is:

| Sport | Fell | Flat | Rose |
|---|---|---|---|
| NBA | −1.3 (SE 1.4, n 711) | +0.4 (0.4, n 7,057) | −1.0 (1.0, n 1,436) |
| NCAAB | −3.0 (2.3, n 460) | 0.0 (0.6, n 3,702) | +0.3 (0.6, n 3,814) |
| NHL | +2.5 (1.8, n 454, all NO legs) | +1.3 (1.2, n 1,015) | +6.5 (3.8, n 35) |

Splitting by a stale last quote (more than 2 h before tip) changes WF Brier by at most 0.00016.

Readings:
- The move is information, and the last mid already contains all of it: w ≈ 1 in every sport. No reversion arm, no momentum arm and no "moved-recently gets more weight" arm beats it.
- The one exception is NHL NO-side falls. There the first mid scored better and the residual is +2.5 (SE 1.8). This matches CLA-637's "NHL points NO" shadow note. It stays shadow lead **S655-3**. It must not become a boost, because walk-forward w did not fall below 1 for NHL (pooled fit).

### P3. Median vs mean in play: halftime remaining-total skew (item 5)

Model: H2 − close/2 = a + b·(H1 − close/2) + e, fitted by OLS on the training dates. The test then checks the probability the final total stays under (NO Over) or goes over (YES) the rung at the normal 90% and 95% quantiles, with three centring arms.

| | NBA | NCAAB |
|---|---|---|
| Train / test games | 210 / 134 | 1,459 / 774 |
| a, b | −0.20, −0.056 | 5.56, 0.337 |
| Residual SD (train) | 14.27 | 13.19 |
| Train median residual | −1.14 (0.08 SD) | −0.38 (0.03 SD) |
| Skew (train) | +0.41 | +0.27 |
| Test residual mean / median / SD | +0.55 / +0.44 / 12.33 | +0.48 / −0.70 / 12.83 |

Test hit rates (%), with the claim in the column header:

| Sport | Arm | NO 90 | NO 95 | YES 90 | YES 95 |
|---|---|---|---|---|---|
| NBA | Normal, mean | 93.3 | 96.3 | 92.5 | 99.3 |
| NBA | Normal, median shift | 91.8 | 94.8 | 94.8 | 99.3 |
| NBA | Empirical quantile | 93.3 | 97.8 | 91.0 | 96.3 |
| NCAAB | Normal, mean | **89.1** | 94.8 | **93.8** | 97.3 |
| NCAAB | Normal, median shift | 88.9 | 94.2 | 93.8 | 98.1 |
| NCAAB | Empirical quantile | 87.9 | 94.1 | 91.7 | 95.3 |

The binomial SE at the 90% rung is 1.1 pp for NCAAB and 2.6 pp for NBA.

Readings:
- **The skew is real and persists out of sample.** In the NCAAB test the residual mean minus median is +1.18 points (0.09 SD). By the CLA-191 rule of thumb (error ≈ 0.175 × (mean − median)/SD per tail), that predicts about 1.6 pp per tail, or about 3.2 pp between the tails. The observed gap between tails is 4.7 pp: NO Over ceilings 89.1% against YES floors 93.8% (t 3.5 vs the 90% claim).
- **Direction matters for boosters.** A symmetric halftime model is *least* safe on extreme NO Over, which is the booster class, and conservative on YES floors.
  - A median shift moves both tails together and does not fix the NO side (88.9%).
  - Empirical quantiles fix the YES side (91.7%) but not the NO side (87.9%). The test period ran +0.48 points hotter than training, and level drift hits the fat right tail hardest.
  - This agrees with CLA-627 (a halftime normal NO Over is 2.7 pts overconfident).
  - It also agrees with sibling CLA-647, which finished during this run. There, the naive H2 = close/2 normal claimed 0.872 on NCAAB YES Over where 0.957 hit, and was overconfident on NO Over. A walk-forward regression fixed most of that. P3 already uses a regression centre (a = 5.56, b = 0.337), so the 4.7 pp NO/YES asymmetry left over here is the **shape** (skew) part, which a centre fix cannot remove.
- **The mirror (EE² axis 3):** the same right skew means a symmetric live model under-prices right-tail YES breakouts (Over at high rungs). That is untested at player level. Shadow lead **S655-2**, no promotion path until a player-level halftime extract exists.
- **Pregame MLB:** the live code's `normal_tail_under` (`research/live_snipe/prewarm_pool.py:893`) still anchors a symmetric normal to the devigged main line. That sets mean = median, and CLA-191 measured −2.31 pp (SE 0.34) on 9,758 MLB NO Over ceilings rated 90%+. No live change is proposed (research-only hold). Spec G7 flags these legs.

### P4. Fill-time ask vs the tracker's last mid, by phase (item 7)

| Phase at placement | n | Games | Hit % | Fill ask % | Tracker mid % | Ask − mid pp | Hit − fill ask pp (SE) | Hit − tracker mid pp | Median quote age |
|---|---|---|---|---|---|---|---|---|---|
| Pregame 60 min+ | 1,066 | 98 | 88.7 | 88.2 | 87.4 | 0.8 | +0.5 (1.1) | +1.3 | 60 |
| Pregame 0–59 min | 613 | 51 | 90.4 | 89.6 | 88.5 | 1.1 | +0.8 (1.2) | +1.9 | 51 |
| In play 0–20 min | 36 | 7 | 88.9 | 91.4 | 88.8 | 2.7 | −2.6 (2.9) | +0.1 | 67 |
| **In play 20+ min** | 84 | 16 | **79.8** | **90.2** | 82.6 | **7.6** | **−10.4 (3.9)** | −2.8 | 113 |

Readings:
- Pregame, the fill ask sits about 1c above the tracker mid and hit rates beat it.
- In play after 20 minutes, the ask had risen 7.6c above the last tracked mid (the cushion had grown), and the leg then hit 10 pp under that ask (t −2.7).
- This is the "cushion chase" CLA-641 found: there −10.2 in the first 20 minutes and −4.1 over all in-play legs, using all asks and the earliest placement. With an 80c+ fill-ask filter, the loss here sits after minute 20.
- Because the minute split moves with the filter, the rule is a **block on in-play cushion chasing**, not a minute-specific price shift.
- Brier is identical for the fill ask and the stale tracker mid (0.1694 vs 0.1688). Neither price is right in play, and only a fresh live mid can be.

---

## 4. Prior evidence this spec relies on (not re-derived)

| Fact | Source | Use here |
|---|---|---|
| Tight mid is the calibrated leg probability. The ask runs about 0.7–1.5 pp rich, and every devig arm (proportional, power, Shin-like side choice, `p_engine`) is null against it. `cal_p` is worst. | CLA-191, CLA-470, CLA-274, CLA-281 | G1 anchor |
| Bid under 30c: the naive mid is wrong (120 legs: mid 50, hit 93%). Use the ask. | CLA-470 | G1 empty-book rule |
| *PROT YES under 96c fails (−6 pp). *PROT mid = standard mid. The tracker does not quote *PROT. | CLA-276, CLA-296, CLA-303 | G1 *PROT rule; *PROT staleness uses the standard twin's quote |
| Screened 90c+ legs that then lose 2c or more of mid hit 87.7% vs a 93.2 first ask (359 legs), calibrated to the current mid | CLA-645 | G4 re-screen |
| Last quote more than 2 h before tip on NBA props: −2 to −3.5 pts | CLA-607 | G2 re-quote |
| Tail-total Kalshi mid absorbs the DK move. A walk-forward book-move offset is worse. 86% of first tail quotes are over 5c wide (wide first mid 0.796 vs hit 0.904). | CLA-643 | G5 hold-only; G1 width |
| Steam computable for 48% of NBA, 41% of NHL and 0% of NFL/NCAAF pregame placements. Prewarm injury gate fails open on `injury_status None`. Pool `phase:"live"` is not read by `preplacement_gate.leg_is_live`. | CLA-650 | G3, G5 and G6 report NOT_EVALUATED, not PASS |
| In-play legs hit about 85% whatever the ask. In-play share raises RFQ markup by +1.04 log per unit share. | CLA-644, CLA-641 | G3 shadow veto; ticket efficiency |
| RFQ EV $0.41 per $1 at mid. Constant 0.40 log markup. Shadow accept rule (fair ticks ≥ 5, Π anchor ÷ quote ≥ 0.35) saved $182 and lost $0 in replay. | CLA-470 | G8 |
| Single-sport fills −0.24 log markup (SE 0.055) | CLA-645 | Ticket construction |
| Steam adds no tail information beyond close + level. A level-scaled empirical tail map absorbs MLB up-steam. NCAAB halftime H2 ≠ close/2. | CLA-647 | G5 hold-only; P3 centre |
| Kalshi fallback start runs 3 h late. Placer does not recompute phase. | CLA-649 | G3 phase must use the event start and recompute at placement |
| Against-moves without news: −3.1 vs the current mid (SE 2.4, 255 legs). Same-team news against-moves: +4.1 (SE 3.2). | CLA-653 (sibling, in progress) | Item 8 null |
| Dabble 16: re-quote just before the slip gives all-16 on 12 of 16 dates vs 9 of 16 with first-quote picks (expected hits 15.51 vs 15.47) | CLA-645 p6 | Dabble timing |
| NHL same-team NO-points ρ +0.12 (cap 2 per team). Safest rung +14.6 pp; switch player rather than tighten. | CLA-642, CLA-305, CLA-306 | Exposure rules |

### Live-code facts checked read-only for this brief (Dec 28, about 06:38 PT)

- `prewarm_pool.py:1026–1035` `combine_probs`: `best_p = 0.5·model_p + 0.5·sharp_p`.
- `prewarm_pool.py:1041–1050` `leg_rank_p`: returns the **ask** for `phase == "live"`, otherwise `0.5·best_p + 0.5·ask`. Ranking in-play legs by the ask is the P4 failure: a risen live ask ranks the leg higher just as it becomes overpriced.
- `prewarm_pool.py:893` `normal_tail_under`: symmetric normal, mean = median (item 5).
- `preplacement_gate.py:482` `leg_is_live` reads only `is_live`/`live`. Around line 1336 the OOS spread limit is 4c.

None of these were changed.

---

## 5. Specification: timing, staleness checks and gates

### 5.1 Exact feature definitions (per leg, at decision time t)

| Feature | Definition | Source |
|---|---|---|
| `bid_t`, `ask_t` | Kalshi best bid and ask for **our side** at t. NO side = 1 − YES ask / 1 − YES bid. | Kalshi orderbook GET at t |
| `width_t` | `ask_t − bid_t` | |
| `p_leg` | `(bid_t + ask_t)/2` if `bid_t ≥ 0.30` and `width_t ≤ 0.05`; `ask_t` if `bid_t < 0.30`; NOT_PRICEABLE otherwise | CLA-470 |
| `kalshi_age_min` | `t − ts(last orderbook read)`, in minutes | Our own GET stamp, not the pool build time |
| `taker_tax_log` | `ln(ask_t / p_leg)` | |
| `mid_screen`, `ts_screen` | `p_leg` at the morning pool build | Pool |
| `move_since_screen` | `p_leg − mid_screen`, in win-chance points | |
| `m60` | Our-side mid at or before t − 60 min. Null means no quote history. | Tracker |
| `phase` | `inplay` if t ≥ start, or `is_live`/`live`/`phase=="live"`; else `pregame` | Kalshi event start (tracker `tip` runs +3 h on some pools: CLA-303 trap) |
| `last_pregame_mid` | Last tight mid before start | Tracker |
| `book_last_update` | Odds API `bookmakers[k].markets[m].last_update` for the matched market. Never the response poll time, never the cache mtime. If every book carries the same stamp as the poll, mark it NOT_EVALUATED. | Odds API v4 5-minute feed |
| `devig_p_now`, `devig_p_15m` | Power-devigged consensus of fresh books (`last_update` ≤ 10 min) at t and at t − 15 min | CLA-188 (power devig calibrates) |
| `book_move_pts` | `devig_p_now − devig_p_15m`, our side | Gap-audit item 8 |
| `kalshi_mid_15m` | Our-side tight mid at t − 15 min | |
| `news_age_min` | Minutes since the last ESPN status change for the player, or for a 20+ min teammate of a player prop | ESPN injuries (CLA-114) |
| `injury_status` | Player's current status. `None` means not found. | Pool |

### 5.2 Timeline (Pacific time)

| When | Action | Gates |
|---|---|---|
| Pool build, morning or T−6 h | Screen at `p_leg`. Record `mid_screen` and `ts_screen`. Apply the 85/90 floors on `p_leg`, never on the ask. | G0, G1 |
| Injury windows: NBA reports in the 90 to 30 min before tip; NHL goalies about 2:30 PM PT | Wait for these. Re-run G6 after the window. Dabble NHL slates finalize after goalies. | G6 |
| T−60 to T−15 min | Re-quote every candidate. Re-screen 90c+ legs that fell 2c or more. Re-check the NCAAB cap (research only; NCAAB stays off live tickets). | G2, G4, G5 |
| Placement (T−15 to T−2 min) | Final orderbook GET 2 min or less before the RFQ. Any HOLD_REQUOTE: wait 5 min, re-quote, re-run, then drop the leg if it still holds. | G2–G8 |
| After start | No new in-play legs (shadow veto). If Blaine explicitly asks for live legs, require a live quote 2 min old or less and no cushion chase (ask − last pregame mid < 3c). Auto-cash-out stays OFF. | G3 |
| Post-mortem | Join fills to the shadow rows. Report hit − p_leg and hit − fill ask by gate action; every NOT_EVALUATED count; markup ln(P/Πanchor). | Section 8 |

### 5.3 Gate table (first failing gate decides; no gate ever boosts)

| Gate | Condition | Action | Evidence |
|---|---|---|---|
| G0 scope | Sport not in the core 6 | BLOCK_SCOPE | Standing rule |
| G0 scope | NCAAB | EXCLUDED_LIVE (research rows only) | Standing rule |
| G1 anchor | `width_t > 0.05` | NOT_PRICEABLE | CLA-470, CLA-643 |
| G1 anchor | `bid_t < 0.30` | Anchor = ask (FLAG) | CLA-470 |
| G1 *PROT | *PROT YES with `ask_t < 0.96` | BLOCK_PROT_UNDER_96 | CLA-276, CLA-296 |
| G2 Kalshi age | `kalshi_age_min > 15`, or no stamp | HOLD_REQUOTE | CLA-607, CLA-645, P1 no-m60 cell |
| G3 phase | In play and live quote > 2 min old | BLOCK_INPLAY_STALE | P1 in-play × age 61–180 −4.5 |
| G3 phase | In play and `ask_t − last_pregame_mid ≥ 0.03` | BLOCK_CUSHION_CHASE | P4 −10.4 (t −2.7) |
| G3 phase | In play otherwise | SHADOW_INPLAY (never boosted) | CLA-644 |
| G4 Kalshi move | `mid_screen ≥ 0.90` and `move_since_screen ≤ −0.02` | RESCREEN at `p_leg` (keep only if it still clears the floor) | CLA-645, P2 w = 1 |
| G5 book steam | No per-book `last_update` | NOT_EVALUATED (never PASS) | CLA-643, CLA-650 |
| G5 book steam | `book_move_pts ≤ −0.03` within 15 min and Kalshi mid moved < 1c | HOLD_REQUOTE 5 min | Item 8; CLA-640 (unabsorbed steam ≥ 4c blocks) |
| G6 news | Player prop and `injury_status is None` | BLOCK_NOT_FOUND | CLA-650 |
| G6 news | `news_age_min ≤ 30` | HOLD_REQUOTE | CLA-114 (Kalshi lags ESPN 10–20 min), CLA-653 |
| G7 tail model | In-play tail total re-priced by a symmetric model | FLAG; use the live mid only | P3 |
| G7 tail model | MLB NO Over priced by `normal_tail_under` | FLAG; −2.3 pp known bias | CLA-191 |
| G8 execution | Ticket fair ticks < 5, or Π anchor ÷ quote < 0.35 | Ticket FLAG (shadow accept rule) | CLA-470 |

### 5.4 Pseudocode

```
for leg in pool:
    q = kalshi_orderbook_get(leg)                      # GET only
    row = new_row(leg, q, now)
    G0..G1: anchor p_leg (tight mid | ask if bid<0.30 | NOT_PRICEABLE)
    G2: if age(q) > 15m -> HOLD_REQUOTE
    G3: if inplay(leg): require age<=2m and ask - last_pregame_mid < 0.03, else BLOCK; flag SHADOW_INPLAY
    G4: if mid_screen >= .90 and p_leg - mid_screen <= -.02 -> RESCREEN (p_leg stays = current mid)
    G5: if no per-book last_update -> NOT_EVALUATED
        elif book_move <= -3 pts in 15m and |kalshi move| < 1c -> HOLD_REQUOTE
    G6: if prop and injury_status is None -> BLOCK_NOT_FOUND
        elif status change <= 30m -> HOLD_REQUOTE
    G7: flags only
    emit row (boost = 0 always)
holds -> sleep 5m, re-run once, then drop
ticket: rank survivors by p_leg (never ask); exposure caps; switch player when safer rung capped
        G8 accept check on the RFQ quote (shadow)
dabble: exactly 16 survivors by p_leg, one per player, re-quoted <= 15m before the slip
```

The full implementation, unexecuted, is in `CLA-655_scripts/cla655_pricing_exec_live_gate.py`. Functions: `evaluate_leg`, `ticket_accept`, `dabble16`.

---

## 6. Impact by objective

| Objective | What this layer does | Expected effect (pre-Dec 27 evidence) |
|---|---|---|
| **Protected star floors (*PROT YES)** | Floor 96c on the protected ask. Staleness uses the standard twin's quote (the tracker does not quote *PROT). News after placement does not change *PROT hit rates (CLA-643). Never re-price *PROT from a book prop: the book loses to the mid (CLA-284). | Avoids the −6 pp sub-96c class. No lift claimed. |
| **Right-tail breakouts (YES high rungs)** | Use the rung's own tight mid. Re-pricing from the near-50% rung loses (CLA-191, Brier +0.00092). A live symmetric model would under-price the right tail (S655-2, shadow). | No lift until a player-level halftime test exists. |
| **Independent extreme tail-total / spread boosters** | p_leg = tight mid. DK move absorbed. In play, never boost NO Over from a normal model (NCAAB 90-rung NO 89.1 vs YES 93.8). Wide first quotes (86% over 5c) are NOT_PRICEABLE until they tighten. | Blocks the overconfident side; keeps the CLA-470 tail-total NO class (93.8% vs 87.2c ask) intact pregame. |
| **Dabble 16-leg accuracy** | Payout is fixed, so only hit probability counts: rank by current mid, re-quote 15 min or less before the slip, exactly 16 legs, NHL after goalies. | All-16 on 12 of 16 dates with re-quote vs 9 of 16 (CLA-645, descriptive). |
| **Combo multiplier efficiency** | Leg spread ≈ 0.009 log per leg, which is negligible. The levers that matter: no in-play legs (+1.04 log markup per unit in-play share), single-sport (−0.24 log), the CLA-470 accept rule, and ranking on mid rather than ask. | At a 37% in-play share, dropping in-play legs is worth about 0.38 log, about 32% of payout (CLA-641). |
| **Pre-bet / post-mortem audit** | One shadow row per leg per decision. NOT_EVALUATED is counted separately. The post-mortem joins fills to rows. | Turns blind gates into visible counts (CLA-650: steam blind on about half of NBA/NHL). |

---

## 7. Shadow-output schema `cla655.pricing_exec_live.v1`

One JSONL row per leg per decision, then one summary row.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla655.pricing_exec_live.v1` |
| `ticker`, `side`, `sport`, `klass` | str | `klass` ∈ prot_yes, prot_no, tail_total_yes/no, game_line_yes/no, prop_yes/no |
| `decided_at` | ISO str | Decision time |
| `phase` | str | pregame / inplay |
| `bid`, `ask`, `width` | float | Our side at decision |
| `p_leg`, `anchor` | float, str | tight_mid / ask_empty_book / none |
| `taker_tax_log` | float | ln(ask/p_leg) |
| `kalshi_age_min` | float | Age of our own orderbook read |
| `mid_screen`, `mid_move_since_screen` | float | Screen mid; win-chance points since then |
| `book_move_pts`, `book_last_update_age_min` | float | Null when NOT_EVALUATED |
| `news_age_min` | float | Minutes since the last status change |
| `gates` | {gate: PASS/FAIL/FLAG/NOT_EVALUATED} | Every gate, even after the decision |
| `action` | str | PASS, HOLD_REQUOTE, RESCREEN, BLOCK_*, NOT_PRICEABLE, SHADOW_INPLAY, EXCLUDED_LIVE |
| `reasons` | [str] | `gate:detail` |
| `boost` | float | Always 0.0 |
| Summary `ticket` | obj | `accept`, `fair_multiple`, `fair_ticks`, `quote_over_fair`, `sum_taker_tax_log` |
| Summary `dabble16` | obj | `n`, `complete` (must be true), `expected_hits`, `legs` |

Post-mortem join keys: `ticker:side` + `decided_at` ↔ `data/real_bets/<slate>_<label>.json` legs and `data/real_kalshi_combos.jsonl` fills (read-only).

---

## 8. Promotion criteria and forward test

These are process gates (G2, G3, G4, G5, G6). They need Blaine's sign-off before any live wiring, and none is a price change. The forward test runs on slates after Blaine approves shadow logging. The Dec 27+ results stay sealed for this brief.

| Gate | Forward claim to test | Pass bar |
|---|---|---|
| G3 BLOCK_CUSHION_CHASE | Blocked in-play legs hit below their fill ask | t ≤ −3.0 on at least 150 legs and 30 games; kept legs not worse than the mid (one-sided t > −1) |
| G3 BLOCK_INPLAY_STALE | In-play legs priced off a pregame mid miss that mid | t ≤ −3.0 on at least 150 legs |
| G2 / G4 re-quote and re-screen | Legs dropped at re-quote hit below the screen ask; kept legs calibrated to the current mid | t ≤ −3.0 on dropped legs (at least 300); kept-leg calibration within ±1 pp per 5c band |
| G5 book steam hold | Held legs that stay unmoved on Kalshi hit below the mid | Needs per-book `last_update` first; then t ≤ −3.0 on at least 100 held legs |
| G6 news hold | Legs placed within 30 min of a status change, without a re-quote, miss the pre-news mid | t ≤ −3.0 |
| G7 / S655-2 skew | Player-level halftime right-tail YES under-priced by a normal model, vs **Kalshi live mid** (not vs the model) | Walk-forward Brier gain over the live mid with t ≥ 3.0 and Holm across this ledger, before any use |
| G8 accept rule | Rejected RFQ quotes would have had a lower realized EV | Replay plus forward ≥ 30 rejections; no false rejection of a ticket with Π anchor ÷ quote ≥ 0.5 |

General requirements for every gate:
- Count every version in the multiple-testing ledger.
- Use Holm across families.
- Keep one untouched holdout.
- Paper-test on single contracts first.
- No promotion without Blaine's yes.

---

## 9. Multiple-testing ledger (`CLA-655_scripts/multiple_testing_ledger.jsonl`)

| Family | Looks | Largest meaningful \|t\| | Promoted |
|---|---|---|---|
| P1 execution decomposition | 32 | 2.66 (in play × 3–5c, +8.5, n 31) | No |
| P2 move-weight walk-forward | 13 | Brier differences within ±0.0003 | No |
| P2b move cells | 9 | 1.71 (NHL rose, n 35) | No |
| P3 halftime tail arms | 24 | 3.97 (NCAAB median-shift YES 95: 98.1 vs 95); 3.5 (normal YES 90) | No: self-calibration, one split, NCAAB off live tickets |
| P4 fill ask vs mid by phase | 4 | 2.67 (in play 20+ min, −10.4) | No |
| **Total** | **82** | Holm 5% bar at 82 looks is about \|z\| 3.4. Only the P3 self-calibration cells clear it, and they are not an edge. | **0** |

---

## 10. Red-team (Maya) and limitations

1. **P4 depends on selection.** The fill ask ≥ 0.80 filter and dedup by earliest placement move the in-play loss between the 0–20 and 20+ minute bins (CLA-641 found the reverse split). Only "in play is bad against its ask" is stable. In-play placements are concentrated on Dec 16–25 (CLA-641: 404 of 424) and in 16–22 games. Treat as a veto candidate, t < 3.
2. **The tracker has no in-play quotes.** Every in-play "mid" in P1 and P4 is a pregame quote. G3's live-quote requirement cannot be backtested from the tracker (NOT_EVALUATED). It needs live orderbook logging.
3. **P2 sees only the first and last quotes.** Intraday reversals between them are invisible. The w ≈ 1 result says the last price is sufficient, not that the path holds no information.
4. **P3 is one chronological split.** Model self-calibration is not an edge against a Kalshi price. The NBA test (134 games) has too little power. The NCAAB test period scored +0.48 points above training (level drift), which inflates YES and deflates NO hit rates alongside the skew. The skew is still present in the test residuals (mean − median +1.18).
5. **The book feed is unaudited for freshness.** Pool `sharp_age_min` is the cache mtime, the Odds API stamp is the poll stamp, and props are cached for up to 720 min (CLA-636). G5 cannot run until per-bookmaker `last_update` is carried into the pool. Until then G5 is NOT_EVALUATED, which is correct and must not be read as PASS.
6. **Missing sports.** NFL, NCAAF and MLB have no tracker leg quotes in this window. Their rows come from CLA-191 (MLB median/mean), CLA-594 (NFL early moves pass through) and CLA-650 (NFL steam 0% computable).
7. **CLA-653 is a sibling still running.** Its news × move numbers are cited from result files, not a finished report.

---

## 11. Files

- Report: this file.
- `research/claude_architect/reports/CLA-655_scripts/`:
  - `p1_exec_decomp.json`, `p2_move_weight_wf.json`, `p2b_move_cells_se.json`, `p3_halftime_median_mean.json`, `p4_live_anchor.json`: results;
  - `multiple_testing_ledger.jsonl`: 82 looks;
  - `cla655_pricing_exec_live_gate.py`: shadow gate, schema `cla655.pricing_exec_live.v1`, not executed;
  - `README.md`: program bodies and golden values.

Stakes, where mentioned, are in dollars. The research-only hold (Dec 27, 12:36 PM PT) applies: nothing here changes live pools, tickets, Dabble slips or models without Blaine's explicit yes.
