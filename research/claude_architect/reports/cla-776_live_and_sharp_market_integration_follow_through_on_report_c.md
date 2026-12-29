# CLA-776 — Live and sharp-market integration: follow-through on CLA-732 (Failure-mode and post-mortem review of the Dec 26 discovery "Findings"), pass 2

December 28, 2026, 10:28–10:55 AM PT. Research only. No bets, RFQs, orders, production edits, daemons, git state changes or network calls. No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. Outcomes come only from placed legs on games dated December 26 or earlier: 44 legs on December 27 games that `pl732.jsonl` files under the December 26 slate were dropped by ticker date. Python ran in this session, so every number below comes from an executed script in `research/claude_architect/reports/CLA-776_scripts/`.

## Executive summary

1. **CLA-732's main fix (concentration cap plus a player-NO-ceiling lint) holds up only in part once you add live timing.** The ceiling lint is null in its first executed test: on 1,182 unique NBA player NO legs, the 17 it flags hit 70.6% against a 70.8% ask, so the ask already prices them. A leg cap of 3 per slate is worth keeping as a variance control: it cuts the most tickets one missed leg kills on a slate from 13 to 3. The player-NO cap of 2 blocks 1,185 copies that hit their asks (+0.06 pp), so I recommend dropping it.
2. **The live checks belong on re-used legs.** In the replay, re-using a leg once its ask has moved 2c or more either way (**REPRICE_2C**) gave −8.8 pp against the ask paid (371 copies, game-clustered SE 3.8). Copies placed inside 20 minutes of start or in play (**IN_PLAY_OR_T20**) gave −3.1 pp (1,302 copies, SE 1.5). Together with LEG_SLATE_3, these three rules block 2,102 copies beyond the standing hand rules, at **−3.14 pp (SE 1.59, z −1.97)**. The legs they keep run +0.66 pp. Both halves of December point the same way, but nothing reaches the t ≥ 3.0 promotion bar.
3. **Dec 25 case.** Derrick Jones Jr. 8+ rebounds NO was bought at 96c at 10:57 AM. It was then re-bought 7 more times at 85c between 3:06 and 4:52 PM: the Kalshi price moved 11c against the leg, and no new news reached our feed. It missed. REPRICE_2C would have blocked all 7 re-buys. The 3+ steals NO leg that sank the three Dec 25 cash-out tickets (+$530.80 realised) has **no placement timestamp on any of its copies**, so no live gate can be replayed on the largest tickets of the window.
4. **Two time-base traps, verified.** (a) `pl732.pt` is the Pacific wall-clock time stored as if it were UTC on every date, so the true epoch is `pt + 28800`; CLA-732's own joins are consistent. (b) The CLA-708/CLA-765 placement epoch `T` is a true epoch on Dec 3–22, but 8 h early on Dec 25–26 and on 343 Dec 23 rows. The fractional-second timestamp layout defeats the `tz` helper. Their teammate-news windows were therefore anchored 8 h early on those dates. My rebuilt join finds news on **373 Dec 25–26 NBA legs that the old join missed**.
5. **The NBA forecast does not take in news during the slate day.** Across 19 slate days, a player's forecast mean moved between intraday snapshots on 581 of 4,526 player-days (most of those on 3 days). Injury status changed on 255, and projected minutes on 19. A news-driven gate cannot lean on the model's probability; it has to re-price from the Kalshi book.
6. **The same-day class monitor adds nothing.** Feeding legs settled earlier the same day into the CLA-732 Learn-then-Test monitor never raised a naive alert earlier than the prior-date monitor did. Every leg it did flag is already blocked by `*PROT` <96c. Keep it alert-only.
7. **Teammate news on the true clock does not explain the `*PROT` <96c shortfall.** That class runs −4.3 pp with news and −3.9 pp without. `*PROT` YES 96c+ went **75/75**. The standing ≥96c floor stays the dominant rule.
8. **Recommendation.** Shadow-run `cla776_reuse_recert_gate.py`. Its hard rules are STALE_BOOK, PROT_LT_96, NCAAB, IN_PLAY_OR_T20, LEG_SLATE_3 and REPRICE_2C. Its warnings are LEG_WAVE_2, NO_CEIL_LINT, UNMODELED_NO, NEWS_UNSEEN and LTT_ALERT. Run it for at least 10 slates. Nothing goes live without Blaine's yes.

---

## 1. What this pass adds over CLA-732 and its live/sharp siblings

CLA-732 turned the seven Dec 26 discovery Findings into ticket-level post-mortems. It found that losses are weighted by exposure (−0.80 pp by leg count, −1.83 pp by copy). It proposed four fixes: a concentration cap plus a NO-ceiling lint, the `*PROT` ≥96c floor, a cash-out ledger fix and a Learn-then-Test (LTT) class monitor. Its `§9` code was never run, and the lint was never tested, because there was no "trailing median" input. CLA-732 also did not address timing, steam, news or in-game state.

This pass does what the brief asks for that topic:

| Gap left by CLA-732 | What this pass did | Section |
|---|---|---|
| NO-ceiling lint untested | First executed test, using the as-of production forecast median at the placement second | 3.1 |
| News timing | Rebuilt the teammate OUT/DOUBTFUL join on the corrected placement epoch; found and fixed the 8 h trap | 2, 3.3 |
| Concentration cap had no time order | Chronological replay by wave; per-rule cells with game-clustered SEs and split halves | 3.4 |
| Live re-use | Re-certification rules for re-used legs (price move, news, late or in play) | 3.4–3.5 |
| LTT monitor used prior dates only | Intra-slate version that also uses legs from games already finished that day | 3.6 |
| Dec 25 cluster | Placement-time audit of the legs CLA-732 named | 3.7 |
| Prototype unexecuted | Executed gate module plus a historical replay of its hard rules | 6, 3.5 |

Earlier live/sharp results reused here rather than re-derived: in-play legs run about −3.6 pp and re-buys in play about −7.4 pp (CLA-763). The tracker has no 60-minute steam window for any `*PROT` leg (CLA-765, CLA-771). Prewarm `*PROT` pool legs carry no fresh sharp input (CLA-763). Tracker quotes are about an hour old, so gates must use a submit-time orderbook GET (CLA-771). Kalshi steam is a re-quote trigger, not an offset (CLA-711, CLA-771).

---

## 2. Data, time base and leakage

| Source | Use | Rows |
|---|---|---|
| `CLA-732_scripts/pl732.jsonl` | Graded placed ticket-legs, Dec 1–26 | 10,202 read; **10,158 kept** after dropping 44 legs on Dec 27 games |
| `CLA-765_scripts/l765.jsonl` | Placement-time mid, 60-minute steam, `lead` (minutes to start), quote class | 9,508 joined |
| `data/predictions/nba_2026-12-DD[_HHMM].json`, DD ≤ 26 | Production NBA pmfs, injury status, tip time; the latest snapshot generated at or before the placement second | 2,231 of 2,769 NBA player-NO copies matched |
| `CLA-646_scripts/nba_out_events.jsonl` | ESPN OUT/DOUBTFUL events: public time `e`, our snapshot time `snap`, run end | 420 events |
| `research/live_snipe/prewarm_pool.py`, `research/FREE_ODDS_SOURCES.md` | Feed staleness constants, Odds API billing | code read only |

**Time base (verified, `a1_build.py`):**

- `pl732.pt` is the Pacific wall-clock time read as UTC: jq `mktime` ignores `%z`, as the CLA-715 README says at line 41. That holds for both the `leg` and the `tl2` sources. True epoch = `pt + 28800`. Check: the tip from the NBA snapshot, minus the corrected placement time, minus the logged `lead`, equals 0 minutes on 1,657 legs and 1 minute on 84. At one point I briefly thought CLA-732's Dec 25–26 as-of quotes looked ahead by about 7 h; that came from assuming `tl2` was a true epoch. Both sides are shifted the same way, so **CLA-732 has no look-ahead**.
- `l765.T` (built from `j650.ts` by the CLA-708 `tz` helper, `CLA-708_scripts/README.md:33`) is a true epoch on Dec 3–22. It is **8 h early on all Dec 25–26 rows and on 343 Dec 23 rows**. The cause is a second timestamp layout, `2026-12-25 16:50:59.xxx-08:00`: character 19 is `.`, so `tz` returns 0. CLA-708's README (line 36) says every kept row "carries an offset", but the helper does not read the offset in this layout.
- **Effect on the teammate-news joins in CLA-708 and CLA-765.** Their window requires news public at or before `T`. With `T` 8 h early, news from the 8 hours before the real placement drops out. In l765, only 13 of 210 Dec 25–26 `*PROT` contracts carry teammate news, against 113 of 293 earlier. My rebuild on the true epoch (`a4_news_copies_cap.py`, same window rules) adds news to 373 Dec 25–26 NBA legs and removes it from 19. Before Dec 23 the two joins agree on 3,579 of 3,722 legs. **CLA-765's "news public but not yet in our snapshot" cells that use Dec 25 rows should be re-run on the corrected clock.**
- **Walk-forward.** No rule here has a fitted parameter. Every threshold was fixed before the data was read: CLA-732 wrote the lint (≤1) and cap (3/2) values, CLA-765 and CLA-771 supplied 2c, and CLA-763/764 supplied 20 min. The LTT monitor uses only prior-date legs plus legs from games already finished at the placement second (end = tip + a fixed sport duration). Stability is shown as Dec 1–16 against Dec 17–26 halves.
- **Units.** "Unique" means first placement per contract per slate. "Copy" means every ticket-leg. SEs are clustered by game (ticker event token) unless the table says date-clustered.

---

## 3. Results

### 3.1 The CLA-732 NO-ceiling lint, first executed test (`a2_no_ceiling_lint.py`)

The lint: player NO where Kalshi threshold N minus forecast median ≤ 1. The median comes from the production pmf in the snapshot that was current at the placement second.

| NBA player NO, unique legs | n | Dates | Hit | Ask | Gap (pp) | SE (date) |
|---|---|---|---|---|---|---|
| All priced | 1,631 | 14 | 89.45% | 88.65% | +0.81 | 0.74 |
| All, by copy | 2,815 | 14 | 88.06% | 88.39% | −0.33 | 1.25 |
| With forecast | 1,182 | 13 | 88.58% | 87.55% | +1.03 | 0.97 |
| **L1 lint (N − median ≤ 1)** | **17** | 4 | 70.59% | 70.82% | −0.24 | 9.91 |
| L2 (≤ 2) | 171 | 11 | 84.80% | 83.89% | +0.91 | 2.67 |
| Model P(NO) < ask − 5 pp | 80 | 8 | 87.50% | 89.29% | −1.79 | 4.83 |
| Model P(NO) < 0.80 | 99 | 8 | 76.77% | 74.82% | +1.95 | 2.19 |
| STL NO (no pmf) | 59 | 4 | 91.53% | 90.36% | +1.17 | 1.75 |

- Flagged legs are cheap legs: the ask already prices the thin cushion. Cushion bands hit their asks (cushion 2: +1.0; 3–4: +0.5; 5+: +1.5). Only cushion = 1 looks bad (13 legs, −9.6 pp, 4 dates).
- **Sorting.** Within these NO legs the ask sorts outcomes best (AUC 0.658). The model's P(NO) gives 0.632 and the z-cushion 0.629. Model minus ask gives **0.434**, so model edge is anti-predictive. This repeats CLA-732 §4.4 inside the NO-ceiling class.
- **Ticket kill tests.** L1 never isolates a ticket (0 kill-test tickets). Dropping STL/BLK NO legs gives 4 kills against 0.89 expected (z 3.74), but 3 of the 4 come from **one** contract (D. Jones Jr. 3+ steals NO, on 3 tickets). That is copy inflation, not a class effect: STL NO legs as a class beat their ask.
- Every one of the 1,182 forecast-matched NO-ceiling players was "Not listed" on the injury report, so the player's own status carries no signal here.

**Verdict:** the lint is downgraded to a warning (NO_CEIL_LINT), and STL/BLK NO to UNMODELED_NO. Neither selects legs. Their only use is to tell the pre-bet audit that a NO leg rests on an unmodelled or thin-cushion stat.

### 3.2 The production NBA forecast does not move within a slate day (`a3_intraday_forecast_motion.py`)

| Measure (19 slate days with 2+ snapshots, Dec 2–26) | Player-days |
|---|---|
| Players in snapshots | 4,526 |
| Any of PTS/REB/AST/3PT mean changed between snapshots | 581 (90 on Dec 3, 128 on Dec 7, 236 on Dec 26; 127 on the other 16 days) |
| Injury status changed | 255 |
| Projected minutes changed | 19 (all Dec 3) |

Snapshots are rewritten several times a day (7 distinct `forecast_built_at` stamps across 8 files on Dec 25), but the means stay the same. On Dec 25, Jokić, Murray, Gobert and Adebayo carry the same rebound mean in all 8 snapshots. D. Jones Jr.'s model P(8+ rebounds NO) was 0.858 at both 10:57 AM and 3:06 PM, while the Kalshi ask fell from 96c to 85c.

**Consequence for live integration.** For NBA props, "is there injury news?" cannot be answered by re-reading our model probability: it is effectively frozen from early morning. News has to act through (a) a **hold** until the news is in our snapshot (CLA-765 L2: 20 minutes) and (b) a **re-price from the Kalshi book** at submit time. That is what REPRICE_2C does. This is a structural finding about the model pipeline, not a betting rule, and it goes to whoever owns the forecast refresh job.

### 3.3 Teammate news on the corrected clock (`a4_news_copies_cap.py`)

These are unique NBA player legs, Dec 3–26, date-clustered. "Unseen" means the news was public before placement but not yet in our snapshot.

| Leg class | News state | n | Hit | Ask | Gap (pp) | SE |
|---|---|---|---|---|---|---|
| Player NO | none | 904 | 88.83% | 88.49% | +0.34 | 1.32 |
| Player NO | seen > 60 min | 619 | 90.79% | 88.76% | +2.03 | 0.91 |
| Player NO | seen ≤ 60 min | 47 | 89.36% | 90.51% | −1.15 | 1.74 |
| Player NO | **unseen** | 64 | 84.38% | 88.39% | **−4.02** | 3.33 |
| `*PROT` YES < 96c | none | 354 | 83.62% | 87.49% | −3.87 | 0.59 |
| `*PROT` YES < 96c | any news | 216 | 84.26% | 88.60% | −4.34 | 2.53 |
| `*PROT` YES < 96c | unseen | 52 | 80.77% | 88.40% | −7.63 | 5.66 |
| `*PROT` YES ≥ 96c | any | 75 | **100%** | 97.5% | +2.4 | — |
| Standard YES | none | 479 | 82.67% | 84.75% | −2.07 | 1.45 |
| Standard YES | any news | 280 | 87.50% | 86.02% | +1.48 | 2.29 |

Dec 25–26 only (news state now recoverable): `*PROT` <96c without news −4.56 pp (121, SE 1.51); with news +2.96 (57); standard YES without news −9.68 (53, 2 dates); player NO +4.3/+5.3 with and without news.

- News does not explain the `*PROT` <96c shortfall: the class runs about −4 pp regardless of news. The ≥96c floor dominates.
- "Unseen" news points the wrong way for NO ceilings (−4.0) and `*PROT` <96c (−7.6). The cells are small, and neither SE clears 2. This matches CLA-765's reading that it is a feed-latency problem (fix the feed, hold 20 minutes), not an offset.
- **Relist trap.** On Dec 25 the only DEN/GSW event in the window was Rui Hachimura OUT, a relist (`first_row` false, `prev_tier` OUT). A "new news since the first copy" rule has to count only first rows or tier escalations, or it fires on stale relists. The prototype's NEWS_UNSEEN warning requires `first_row or prev_tier not in {OUT, DOUBTFUL}`.

### 3.4 Chronological copy replay: cap and re-certification (`a4_news_copies_cap.py`, `a4b_copy_se.py`)

Rows are the 6,569 timed copies that pass the standing hand rules (`*PROT` <96c, NCAAB). Waves are ticket placement times clustered with a 20-minute gap. "Copy" compares each copy to the ask paid for it; "unique" compares each contract to its first ask.

| Cell | Copies | Gap per copy (pp) | SE (game) | Unique | Gap per unique (pp) | Dec 1–16 / Dec 17–26 (copy) |
|---|---|---|---|---|---|---|
| Copy rank 1 | 3,661 | +0.45 | 0.59 | 3,661 | +0.45 | +0.30 / +0.60 |
| Rank 2–3 | 1,877 | −0.92 | 1.18 | 1,201 | −0.09 | −2.53 / +0.38 |
| **Rank 4+ (= LEG_SLATE_3)** | 1,031 | **−3.43** | 2.88 | 339 | −2.09 | −5.57 / −1.23 |
| LEG_WAVE_2 | 1,143 | −3.19 | 2.77 | 498 | −1.62 | −4.89 / −0.88 |
| PLAYER_NO_2 only | 1,185 | +0.06 | 1.37 | 903 | +0.45 | −1.97 / +1.58 |
| Re-use after ask rose ≥ 2c | 157 | −6.57 | 4.75 | 100 | +0.19 | −3.85 / −8.21 |
| Re-use after ask fell ≥ 2c | 60 | −7.83 | 10.83 | 34 | −8.21 | — |
| **Re-use < 20 min to start or in play** | 405 | **−5.33** | 2.38 | 283 | −3.22 | −8.05 / −2.81 |
| Re-use after new teammate news | 138 | −4.81 | 7.26 | 56 | +2.21 | — |
| Re-use passing all re-certification | 2,327 | −1.02 | 1.82 | 947 | +0.74 | −2.87 / +0.77 |

How to read this:

- **A rise is overpayment, a fall is information.** After a rise of 2c or more, the leg still hits about its *first* price (+0.19 unique), so re-buying throws the move away (−6.6 per copy). This matches CLA-765's −9.1. After a fall of 2c or more, the leg misses its first price by 8 pp: the market has learned something our frozen model has not (§3.2). Both cases lead to the same rule, re-price and decide fresh: **REPRICE_2C on |Δask| ≥ 2c**.
- **Late and in-play re-use** is the only cell whose copy-level |z| exceeds 2 (−5.33, z −2.24), and it is negative in both halves. It repeats CLA-763 and CLA-764 on a different cut.
- The **player-NO cap** CLA-732 proposed is supply loss for nothing: 1,185 copies hit their asks. Drop it. LEG_SLATE_3 and the standing order to vary players across tickets already cover concentration.
- Only 5.4% of re-used copies are re-bought after a rise and 2.1% after a fall; the mean drift is +0.18c. Most re-use happens at an unchanged price, and those copies are fine (+0.74 unique).

### 3.5 Hard-rule replay of the prototype (`a7_gate_replay.py`)

All 9,426 timed copies. STALE_BOOK cannot be replayed, because no submit-time book age is on disk.

| Rule set | Copies | Hit | Ask | Gap (pp) | SE (game) | z |
|---|---|---|---|---|---|---|
| Kept by every rule | 4,467 | 87.55% | 86.89% | **+0.66** | 0.77 | 0.86 |
| Blocked by any rule | 4,959 | 83.87% | 88.02% | −4.15 | 1.10 | −3.78 |
| PROT_LT_96 (standing) | 1,684 | 82.78% | 89.09% | −6.31 | 1.82 | −3.46 |
| NCAAB (standing) | 1,173 | 83.46% | 86.33% | −2.87 | 2.40 | −1.19 |
| IN_PLAY_OR_T20 | 1,302 | 85.33% | 88.43% | −3.10 | 1.49 | −2.09 |
| LEG_SLATE_3 | 1,623 | 83.86% | 88.40% | −4.55 | 2.07 | −2.19 |
| REPRICE_2C | 371 | 80.32% | 89.11% | **−8.78** | 3.80 | −2.31 |
| **New rules only, after the hand rules** | 2,102 | 84.97% | 88.11% | **−3.14** | 1.59 | **−1.97** |
| … Dec 1–16 / Dec 17–26 | 971 / 1,131 | | | −4.51 / −1.97 | 3.01 / 1.42 | −1.50 / −1.39 |

- **Supply cost.** All rules together block 52.6% of historical copies. The hand rules account for about 30 points of that and the three new rules for about 22. Of 241 timed tickets, only 25 avoid every rule (1 held win against 2.24 expected from asks). The other 216 had 0 held wins against 5.37 expected. LEG_SLATE_3 needs no new supply: it forces the player variation the standing orders already require. REPRICE_2C and IN_PLAY_OR_T20 mostly move timing (place once, early, at a fresh book).
- The incremental z is −1.97. The direction holds in both halves, but this is not a promotion.

### 3.6 Concentration and blast radius

The most tickets killed by a single missed leg on any one slate, before and after (hand rules plus the CLA-732 cap):

| Slate | Dec 3 | Dec 11 | Dec 17 | Dec 21 | Dec 25 | Dec 26 |
|---|---|---|---|---|---|---|
| Before | 13 | 10 | 8 | 7 | 10 | 13 |
| After | 3 | 2 | 3 | 3 | 3 | 3 |

The worst single misses before the cap were B. Ingram 2+ assists `*PROT` YES (13 tickets, Dec 26), McDavid 3+ points NO (13, Dec 3), O'Reilly 2+ points NO (12, Dec 3), four Dec 3 NBA standard YES legs (12 each), and N. Claxton 10+ rebounds NO (11, Dec 26). After the cap, no leg sits on more than 3 tickets. This is a variance control: it spreads misses rather than raising the mean hit rate, which is what CLA-732 and CLA-488 said.

### 3.7 Same-day LTT class monitor (`a5_intraslate_ltt.py`)

The question is whether legs from games that ended earlier the same slate raise the CLA-732 class alarm in time for later waves.

- Only 1,473 of 9,415 timed copies had **any** finished same-day game before they were placed; most waves go in before the first game ends.
- **Naive α 0.05:** same-day evidence never fired an alarm that the prior-date monitor had not already fired (0 "live only" copies). Bonferroni: once, Dec 23 NBA `*PROT` 90–96c, 7 copies.
- Every alarmed copy, under both variants, is a `*PROT` <96c or NCAAB leg (hand-rule share 1.0). After the hand rules, both monitors flag nothing.
- With series-based typing, the Bonferroni block also fires on NBA `*PROT` 90–96c on Dec 25–26. CLA-732 reported only NFL `*PROT` under 90c on Dec 26; the difference is class typing, and both sets are hand-rule classes.

**Verdict:** LTT_ALERT stays a warning. Its future value is catching a new bad class that the hand rules do not cover.

### 3.8 The Dec 25 cluster at the placement second (`a6_dec25_cluster.py`)

| Leg | Result | Copies (timed) | Price path | What a live gate sees |
|---|---|---|---|---|
| D. Jones Jr. 8+ REB NO (DEN@GSW, tip 7:30 PM PT) | miss | 8 | 96c at 10:57 AM (wave 0) → 85c at 3:06–4:52 PM (waves 1–2) | REPRICE_2C on copies 2–8 (−11c, no new news in our feed, model frozen at 0.858); LEG_SLATE_3 on 5–8 |
| D. Jones Jr. 3+ STL NO | miss (cash-outs +$364.27, +$97.25, +$69.28) | **0 of 3** | 90c | Untimed: placement stamp missing; UNMODELED_NO (no steals pmf) |
| MIA 8+ REB `*PROT` YES (ticker `MIAGANTETOKOUNMPO7-8`) | miss | 10 | 90c at 10:40–11:00 AM, 30–50 min before tip | PROT_LT_96 on all 10; LEG_SLATE_3 on 4–10 |
| D. Jones Jr. 25+ PRA NO | hit | 2 | 85c | pass |

The Dec 25 losses were, in order: a sub-96c `*PROT` leg reused 10 times inside one hour; a NO ceiling re-bought 7 times after the Kalshi book had moved 11c against it; and an unmodelled steals NO on three large untimed tickets. The proposed hard rules would have blocked the first two. Nothing on disk lets any rule replay the third: **every live ticket needs a placement timestamp** (the pre-bet audit should BLOCK when it is missing).

---

## 4. Combining with Odds API 5M sharp steam, injury news and live in-game state

### 4.1 What each feed can and cannot gate, by leg family

| Leg family | Sharp steam (Odds API) | Injury news | In-game state | Gate |
|---|---|---|---|---|
| `*PROT` YES star floors | **None.** Pool legs carry no fresh sharp input (CLA-763: 185 of 17,189 snapshots, all 111–261 min old); tracker has no `*PROT` steam window | Hold 20 min when a teammate event is public but not yet in our snapshot (NEWS_UNSEEN). News does not explain the <96c shortfall (§3.3) | IN_PLAY_OR_T20 hard | PROT_LT_96 hard; REPRICE_2C on reuse |
| Player NO ceilings | None | Same hold; "unseen" −4.0 (n 64, not significant) | IN_PLAY_OR_T20 (in play −5.6 per copy) | REPRICE_2C; NO_CEIL_LINT and UNMODELED_NO warnings only |
| Right-tail breakout YES | Props feed only, if fresh (see 4.2) | Teammate OUT raises usage: a re-price trigger, never an automatic boost | Block in play | REPRICE_2C; no boost from steam (CLA-711: steam passes through to the mid) |
| Extreme tail-total / alt-spread NO boosters | Game-line feed (20-minute cache, `prewarm_pool.py:576,589`). Steam ≥ 2 pts against → re-quote, never boost | Starter or goalie OUT → re-quote | Pre-game only; CLA-771's in-play extreme NO shadow (51/52, but 32 of the 52 on one non-tight slate) stays in shadow | Independent boosters stay independent (CLA-751); REPRICE_2C applies on reuse |
| Dabble 16-leg slips | Book props as a cross-check | NHL: wait for the 2:30 PM PT goalie and injury reports (standing). NBA: the model is frozen intraday (§3.2), so re-check any slip player with news before finalising | n/a (pregame) | Exactly 16 legs always; swap the player, never shrink the slip |

### 4.2 Timing and staleness rules (pseudocode, evaluated at the submit second)

```
for each proposed ticket:
  book = GET /markets/{ticker}/orderbook for every leg           # fresh, never the tracker quote (CLA-771)
  if book.age_s > 30 or book missing:               BLOCK STALE_BOOK
  if placement_timestamp is None:                   BLOCK NO_STAMP (pre-bet audit; §3.8)
  for leg in ticket:
    lead = (tip_utc - now) / 60                       # tip from the game feed; the Kalshi occurrence
                                                      # datetime is unreliable (CLA-649, CLA-763)
    if lead < 20 or game_state != "pre":            BLOCK IN_PLAY_OR_T20
    if leg is *PROT YES and ask < 0.96:             BLOCK PROT_LT_96
    if sport == ncaab:                               BLOCK NCAAB_EXCLUDED
    r = copies_this_slate(leg) + 1
    if r > 3:                                        BLOCK LEG_SLATE_3      -> switch player, never a tighter rung
    if r >= 2 and abs(ask - first_ask(leg)) >= 0.02: BLOCK REPRICE_2C       -> treat as a new leg decision next wave
    news = teammate OUT/DOUBTFUL events with e <= now, e >= now-24h, run_end >= now-6h,
           first_row or tier escalation (relists ignored)
    if news public and news.snap > now:              WARN NEWS_UNSEEN; hold 20 min, then re-run the gate
    if sharp game line used and sharp_age_min > 20:  drop the sharp input (cache max age)
    if sharp prop used and prop_age_min > 20:        drop the sharp input      # current code allows 720 min
  record the ticket in SlateState only after the live system actually submits it
```

**Staleness thresholds.** Game lines: 20 minutes, which is the existing cache (`prewarm_pool.py:576,589`). Props: the current code accepts prop caches up to **720 minutes** old (`prewarm_pool.py:577,615`). Any gate that uses a prop sharp price should require 20 minutes or less. Book: 30 seconds. News: our snapshot ≤ 10 minutes behind ESPN (CLA-765 L1), otherwise hold 20 minutes.

**5M plan budget (an estimate from the billing rule, not a measured call).** Props cost markets × regions per event call (`FREE_ODDS_SOURCES.md:241`). A 5-minute poll of 6 NBA prop markets in 1 region over 10 games for 6 hours is 10 × 6 × 72 = 4,320 credits per slate. That is under 0.1% of a 5,000,000-credit month, so freshness is not credit-bound. No authenticated call was made or verified here.

---

## 5. Impact on winning each parlay leg

- **Protected star floors.** The ≥96c floor is confirmed again: 75/75 here, and the class beats its ask in every copy-rank cell (§3.4). Below 96c, neither news nor timing rescues the class (−3.9 to −7.6 pp). No change: PROT_LT_96 stays hard, and *PROT stays mandatory on every YES player prop.
- **Right-tail breakouts.** No new outcome data in this pass. Teammate news is a re-price trigger, not a boost: news-flagged standard YES legs beat their ask by +1.5 pp only once the market had absorbed the news.
- **Independent tail-total and spread boosters.** Line NO legs that pass LEG_SLATE_3 and the re-use checks run +2.8 pp per copy (348 copies, SE 2.3; `a4b_out.json`, `proposed_keep`). Keep them independent of the player legs and subject to the same REPRICE_2C and LEG_SLATE_3 rules.
- **Dabble 16-leg accuracy.** No graded Dabble data after Dec 11 is readable here, and CLA-739 reports the Dabble grader crashing since Dec 26. Process only: re-check slip players who have intraday news, because the model will not update for them. Slips stay at exactly 16 legs.
- **Combo multiplier efficiency.** The cap moves exposure, not the mean. A ticket built from kept copies holds legs that ran +0.66 pp against their asks; a touched ticket holds legs at −4.15. On a 20-leg ticket at an average 0.88 ask, −4 pp per leg cuts the held-win probability from about 7.8% to about 3.1% (0.84²⁰), so removing blocked legs matters more as tickets lengthen.
- **Pre-bet and post-mortem auditing.** (a) BLOCK when a ticket has no placement stamp. (b) Store stamps in UTC with an explicit offset; both the `mktime` trap and the fractional-second trap corrupt every downstream timing join. (c) Keep `held_win` separate from `realized_result` (CLA-732 fix 3). (d) The shadow row in §7 records each copy's rank, price path and news state, so the next post-mortem needs no rebuild.

---

## 6. Prototype

`CLA-776_scripts/cla776_reuse_recert_gate.py` (stdlib only, read-only, never imported by the placer):

- `LegCopy` and `SlateState` dataclasses; `evaluate(copy, state)` returns hard and soft reasons and a verdict; `shadow_ticket(...)` writes the §7 row. `SlateState.record` is called only for tickets the live system actually submitted, so shadow state mirrors reality.
- `python3 cla776_reuse_recert_gate.py` runs 12 assert statements covering the Dec 25 re-price pattern, the 4th-copy cap, the `*PROT` 95c/96c boundary, the 15-minute-to-tip block, a stale book, the lint and steals-NO warnings, an NCAAB block and the shadow-row schema. **Result: all passed.**
- `a7_gate_replay.py` replays the same hard rules (except STALE_BOOK) on history (§3.5).

---

## 7. Shadow-output schema (one JSON line per proposed ticket)

```json
{
  "schema": "cla776.reuse_recert_shadow.v1",
  "ticket_label": "D29_W2_T04",
  "asof_utc": "2026-12-29T23:10:05Z",
  "placement_stamp_utc": "2026-12-29T23:10:04Z",
  "n_legs": 12, "ask_product": 0.291,
  "legs": [
    {"leg": "KXNBAREB-26DEC29DENXXX-DENDJONES5-8:no", "rank": 2, "ask_now": 0.85, "ask_first": 0.96,
     "book_age_s": 4.1, "lead_min": 263.0, "sharp_age_min": null, "news": {"public": true, "seen": true, "first_row": false},
     "fc_p_side": 0.858, "fc_snapshot_utc": "2026-12-29T22:45:16Z",
     "hard": ["REPRICE_2C"], "soft": ["LEG_WAVE_2"], "verdict": "BLOCK"}
  ],
  "would_block": true, "block_reasons": ["REPRICE_2C"], "warn_reasons": ["LEG_WAVE_2"],
  "slate_exposure": {"max_copies_any_leg": 3, "legs_at_cap": 2},
  "outcome": {"held_win": null, "realized_result": null, "missed_legs": null}
}
```

The ticket label and timestamps above are placeholders. `outcome` is filled the next morning from settlement and close rows; `realized_result` ∈ {settled_win, settled_loss, cash_out}.

---

## 8. Promotion criteria

Nothing here goes into live parlays, Dabble slips or live model code without Blaine's explicit yes.

| Item | Shadow period | Promote if |
|---|---|---|
| REPRICE_2C, IN_PLAY_OR_T20, LEG_SLATE_3 (as one set) | ≥ 10 slates, new data only (the Dec 27+ holdout stays sealed for research) | Blocked copies miss their submit-time asks by ≥ 3 pp with game-clustered t ≥ 3.0 on ≥ 600 copies; **and** kept copies are within ±1 pp of their asks; **and** the incremental ticket kill test after the hand rules beats an ask-matched placebo with z ≥ 2 |
| STALE_BOOK, NO_STAMP | none (audit hygiene, no hit-rate claim) | Blaine approves it as a pre-bet audit rule |
| NO_CEIL_LINT, UNMODELED_NO, LEG_WAVE_2, NEWS_UNSEEN, LTT_ALERT | open-ended | Warnings only. A warning becomes a gate only with forward t ≥ 3.0 on ≥ 300 unique legs over ≥ 10 dates |
| PLAYER_NO_2 cap (CLA-732) | — | **Withdrawn** (§3.4: +0.06 pp on 1,185 copies) |
| Sharp-prop max age 720 → 20 min | — | A code change for whoever owns `prewarm_pool.py`, after Blaine says yes; no hit-rate claim |
| Time-base fixes (UTC stamps; `tz` helper for fractional seconds) | — | Spec for the owners of `build_legs.py` and the CLA-708 extract; this worker edits nothing |

---

## 9. Multiple-testing ledger

| Family | Looks |
|---|---|
| NO-ceiling lint (4 rules × flag/model/copies/halves, 7 stats, 5 cushion bands, 4 AUCs, 4 kill tests, drift) | 27 |
| Teammate news on the true clock (4 classes × 5 states, 8 Dec 25–26 cells) | 28 |
| Copy rank, cap and re-certification cells | 12 |
| Intra-slate LTT (2 variants × prior/live) | 4 |
| Gate replay (5 rules × any/only, incremental, halves) | 13 |
| **This brief** | **84 looks, 0 promotions** |

The only rules reported as confirmed (`*PROT` ≥96c and the NCAAB exclusion) were set before this brief.

## 10. Limitations and unverified points

- 52% of historical copies would be blocked, so the replay measures which legs get removed, not what tickets would have been built instead.
- Copies of one contract share one outcome; game clustering handles that, but same-game player legs on different contracts are still assumed independent (CLA-348/751 found them near-independent against the mid).
- REPRICE_2C is measured on submit asks logged in the ledger, not on a fresh orderbook GET, so the ≥ 2c moves include ticket-to-ticket tick noise.
- Dec 25–26 placements without any stamp (364 ticket-legs, including the three Dec 25 cash-out tickets) are outside every timed test.
- Game end times in §3.6 use fixed sport durations (NBA 150 min, NHL 160, NFL 200, NCAAB 130, NCAAF 210, MLB 190), not box-score end times.
- The Odds API credit estimate is arithmetic on the documented billing rule, not a measured call.
- The CLA-765 cells affected by the Dec 25–26 clock shift were not re-run here. I rebuilt the join but did not reproduce CLA-765's exact cells.

## 11. Reproducibility (`research/claude_architect/reports/CLA-776_scripts/`)

| File | What |
|---|---|
| `a1_build.py` → `p776.jsonl` | 10,158 ticket-legs with corrected true epoch `t`, l765 live fields, as-of NBA forecast fields |
| `common.py` | leg typing by series, hand rules, gap and kill-test helpers |
| `a2_no_ceiling_lint.py` → `a2_out.json`, `a2_nba_no_unique.jsonl` | §3.1 |
| `a3_intraday_forecast_motion.py` → `a3_out.json` | §3.2 |
| `a4_news_copies_cap.py` → `a4_out.json`, `a4_copies.jsonl` | §3.3, §3.4, §3.6 |
| `a4b_copy_se.py` → `a4b_out.json` | §3.4 SEs and halves |
| `a5_intraslate_ltt.py` → `a5_out.json` | §3.7 |
| `a6_dec25_cluster.py` → `a6_out.json` | §3.8 |
| `a7_gate_replay.py` → `a7_out.json` | §3.5 |
| `cla776_reuse_recert_gate.py` | §6 prototype with tests |

Run in order: `python3 a1_build.py`, then the `a2`–`a7` scripts, then `python3 cla776_reuse_recert_gate.py`, all with absolute paths from `/workspace/master-betting`.
