# CLA-646 — Live and Sharp-Market Integration: Source status

Claude Architect, Worker 8, December 28, 2026 (06:15–07:20 AM PT). Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. Results for games on or after December 27 were not opened: the Dec 26–28 prewarm pool snapshots were used for decision-time metadata only (prices, flags, timestamps), never for outcomes.

Tooling note: `python3` is refused in this worker shell, so every number below comes from jq programs (recorded in `CLA-646_scripts/README.md`). The Python prototype `CLA-646_scripts/cla646_source_status.py` has **not been executed**.

---

## 0. Bottom line

1. **What the topic is.** "Source status" is a section heading in `research/discovery/2026-12-26_discovery.md`, the scout's note on which discovery feeds it could reach (the Reddit RSS pages returned HTML placeholders, web search returned 429, the arXiv page worked). It contains no betting hypothesis. As the seven earlier lenses on this heading did (CLA-182, 209, 272, 300, 370, 461, 577), this report tests the nearest leg-level reading: **is each data source feeding a leg fresh and trustworthy at the moment we place, and does its status, combined with sharp-book steam, injury news and in-game state, change how often the leg wins?**
2. **The Odds API `last_update` is a poll stamp, not a line-change time (new).** In the 04:31 PT cache, all 3,507 bookmaker-market rows across NBA, NFL, NHL and NCAAF were stamped 0.4–0.6 min (median) and at most 7.0 min before the fetch, even though the games were 6.5 to 15+ hours away. Neither the pool's `sharp_age_min` (cache-file age; CLA-635) nor `last_update` tells you when a line moved. **Steam can only be measured by diffing consecutive snapshots.** The spec in §5 stores the snapshots and computes it.
3. **Most of what the pool calls "sharp" is not a quoted price (new).** Over 88 pool snapshots (24,577 leg-rows, 1,641 unique legs), only 265 rows carry a quoted sharp price (`odds_api_h2h` 261, `odds_api_spreads:exact` 4). The rest come from transformations: spreads through a moneyline-margin model, team totals derived from the main total, alt totals shifted under a normal model, or one-sided prop overs. Derived share of sharp-sourced rows: NBA 89%, NFL 98%, NHL 99%, NCAAF 99%. The 185 prop-sourced NBA rows were built from prop caches with a median age of 119 min and a maximum of 261 min. **Derived sharp numbers can be telemetry, but they cannot be a veto or a boost.**
4. **The pool keeps legs that the standing rules already fail (new count).** 84% of NBA protected rows (10,413 of 12,352) and 95% of NFL protected rows (3,616 of 3,808) are `*PROT YES` legs with an ask under 96¢. That band hit about 6 pp under its ask (CLA-276/296; CLA-635: 0.840 vs 0.892, z −2.33). In addition, 10% of rows (2,464) are live-phase legs; legs placed after the start ran −4.1 to −5.5 pp against the ask (CLA-635/641). On live-phase legs, the cached sharp number disagreed with the Kalshi mid by more than 5¢ on 44% and by more than 10¢ on 19%.
5. **Graded test, new: does Kalshi absorb ESPN injury news, and does the re-quote overshoot?** For 11,115 tight-quote NBA tracker legs (width ≤ 5¢; Dec 3–26), a leg is labeled by teammate news at the decision time (tip − 60): *none*, *unabsorbed* (a teammate went Out or Doubtful in the last 24 h and the leg's Kalshi quote has not changed since), or *absorbed* (the quote changed after the news).
   - **Unabsorbed is null.** YES floors −1.3 pp vs mid (SE 2.1), NO ceilings +0.5 (SE 1.5).
   - **Absorbed NO ceilings beat the mid by +3.5 pp** (n 1,683, 46 games, SE 1.2, z 2.9). The sign held in all three date thirds (+3.1, +4.2, +2.9). Legs with the same quote age and no news were +0.1. **Absorbed YES floors ran −1.8** (SE 1.7), and −4.8 at 90¢+ (SE 2.9, n 171).
   - **Walk-forward fails the bar.** A prior-dates-only offset improves Brier by 0.00103 (t −1.23); at 90¢+ the gain is 0.00102 (t −1.32). The promotion bar is t ≥ 3.0.
   - Reading: after a teammate is ruled out, the market raises the rest of the roster's ladders a little too far. This is logged as **shadow lead NEWS-ABS-1**. Its only permitted live consequence would be a *negative* one, and only after Blaine's sign-off: never boost a YES floor (protected star floor or right-tail breakout) because a teammate is out once Kalshi has re-quoted.
6. **Records cannot audit the protected path (new).** On the 14 Dec 25–26 protected-path tickets on disk ($70.28, 884 legs), the leg rows record **no quote time on any leg and an injury status on 29 of 884**. The 20 pool-path tickets ($99.59, 579 legs) record both on every leg, but their files say `protected_picks: false`. So every protected ticket is missing the source-status record that a post-mortem needs. The §6 schema fixes this.
7. **Previous lenses stand.** Quote age, model age and "look" age are telemetry; they never beat the mid out of sample (CLA-182/209/272/461). The only inputs that carry information are: started games, one-sided or wide books, *PROT YES under 96¢, fresh Out/Doubtful labels (they predict voids, not misses), and unabsorbed book steam of 4¢ or more against the leg (CLA-640). §5 turns these into a single ordered gate and adds two sharp-validity rules from this report (§3).

Nothing here is promotable. No leg probability is raised anywhere in this spec.

---

## 1. Scope and inputs

| Input | Use | Rows |
|---|---|---|
| `data/prewarm_pool/pool_2026122{6,7,8}T*.json` (88 snapshots) | decision-time source fields per leg | 24,577 leg-rows, 1,641 unique ticker:side |
| `data/prewarm_pool/odds_cache/game_{nba,nfl,nhl,ncaaf}.json` (Dec 28 04:31 PT) | Odds API timestamp semantics | 3,507 bookmaker-market rows |
| `data/real_bets/2026-12-2{5,6}_*.json` (39 files) | placement-record coverage | 1,503 legs on 36 placed tickets; 3 more files (176 legs) with `placed: null` |
| `CLA-209_scripts/asof.jsonl` | NBA tracker legs with the quote in force at tip − 60 and the outcome | 14,230 NBA legs, 11,364 with a quote at tip − 60 |
| `CLA-300_scripts/espn_labels.jsonl` | ESPN injury tiers with snapshot time and note time | 16,475 NBA rows, 139 snapshots, Dec 1–27 |

Sports: NBA, NFL, NHL and NCAAF appear in the pools. NCAAB is excluded from the pool by default and is not used on live tickets. MLB is out of season. The graded test is NBA only; the tracker holds no graded NFL, NCAAF or MLB props, and NHL and NCAAB do not have an ESPN injury tier extract on disk.

Conventions: mid = (ask + bid)/2 if bid ≥ 0.30, else the ask (the CLA-470 anchor). Hit = settled result equals the leg's side. Standard errors are clustered by game: SE = sqrt(Σ_game (Σ residual)²)/n, where residual = hit − mid. "pp" means percentage points.

---

## 2. Source map: what each source is, when it updates, and how it goes stale

| # | Source | Update cadence (measured) | Freshness field that exists today | What that field actually measures | Failure mode | Evidence |
|---|---|---|---|---|---|---|
| S1 | Kalshi orderbook (ask, bid) | Read per placer run; the tracker logs only on change | tracker `t`, pool `side_ask` at `generated_pt` | tracker: time since the quote last **changed** (`ft_common.py:61-63`); pool: time of the read | one-sided book (bid < 0.30) → anchor is the ask; wide book; a quote that has not changed is not the same as a quote nobody checked | CLA-209, CLA-637 |
| S2 | The Odds API game odds (5-min feed) | prewarm reuses the cache if under 20 min old (`prewarm_pool.py:589`) | `sharp_age_min` | **cache-file mtime age**, one value per file (`prewarm_pool.py:598`) | stale props cache (up to 261 min in pools; 384 min recorded in `sharp_info.prop_caches`); derived, not quoted | §3.1–3.3; CLA-635 |
| S2b | Bookmaker `last_update` inside the payload | per poll | not used by the pool | **The Odds API's poll time** (≤ 7 min old for every book, 6.5–15 h before start) | mistaken for a line-change time | §3.1 |
| S3 | ESPN injury snapshots (NBA `data/raw/nba_v2/injuries`, NFL `nfl_v4`) | ~5 per day; cluster ~75 min before tips | snapshot ts, note time | snapshot time; the note time precedes the first snapshot showing it by 128 min (median) | labels go stale after ~180 min; the NFL feed keeps only the 25 newest entries per team, so "not listed" ≠ "cleared" | CLA-300, CLA-370 |
| S4 | Live in-game state (ESPN scoreboard/tape) | per poll | tape ts | time of the last score update | stale tape score (−2 pts); a pregame price is reused after tip | CLA-124, CLA-638, CLA-641 |
| S5 | Model forecast | per model run | `forecast_generated`, `cal_p` | model run time; `cal_p` is ask-anchored | anchoring trap (it is not independent of the price) | CLA-586 |

---

## 3. New measurements

### 3.1 The Odds API timestamps are poll stamps (P2)

Cache mtime: Dec 28 04:31:07 PT. Age = mtime − `bookmakers[].markets[].last_update`.

| File | Market rows | Books | Pinnacle rows | Median age (min) | p90 | Max | Rows > 10 min | Minutes to first start |
|---|---|---|---|---|---|---|---|---|
| game_nba | 364 | 35 | 12 | 0.57 | 1.05 | 3.3 | 0 | 729 |
| game_nfl | 1,270 | 33 | 42 | 0.42 | 1.00 | 3.2 | 0 | 764 |
| game_nhl | 606 | 33 | 18 | 0.53 | 0.93 | 7.0 | 0 | 399 |
| game_ncaaf | 1,267 | 25 | 57 | 0.47 | 0.88 | 4.0 | 0 | 389 |

At 4:31 AM PT, 6.5 hours to several days before the start, sportsbooks do not re-price every market within the same minute. A stamp that is under a minute old on every market therefore records when The Odds API last scraped the book, not when the line changed. **Consequence:** a "fresh `last_update`" is a necessary condition for using a book number (the scrape is recent) but says nothing about steam. Steam = the difference in the de-vigged probability between two stored snapshots taken ≤ 10 min apart (§5, S2 rules). The repository keeps only the newest cache file per sport, so no line history exists outside `odds_hist.db`. That database is the approved read-only source for the history, but this brief forbids opening it.

### 3.2 Gate firing rates in the prewarm pools (P3)

88 snapshots, Dec 26 19:19 PT → Dec 28 04:31 PT. Rows = leg × snapshot.

| Sport | Rows | Live phase | Width > 5¢ | Bid < 0.30 | *PROT YES ask < 0.96 (of PROT rows) | Sharp derived | Sharp cache > 20 min | Listed status (NBA DTD/Q; NFL Q/Active) | Prop with no injury field | No model or sharp p |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 15,776 | 1,212 (7.7%) | 1,687 (10.7%) | 0 | 10,413 of 12,352 (84.3%) | 3,125 | 185 | 279 | 883 | 995 |
| NFL | 5,689 | 918 (16.1%) | 1,309 (23.0%) | 0 | 3,616 of 3,808 (95.0%) | 1,805 | 0 | 2,733 (2,695 "Active") | 1,075 | 791 |
| NHL | 2,717 | 330 (12.1%) | 671 (24.7%) | 0 | — | 2,586 | 0 | 0 (no feed) | 0 | 115 |
| NCAAF | 395 | 4 | 1 | 0 | — | 391 | 0 | 0 (no feed) | 0 | 4 |
| **All** | **24,577** | **2,464 (10.0%)** | **3,668** | **0** | **14,029 of 16,160 (86.8%)** | **7,907** | **185** | **3,012** | **1,958** | **1,905** |

Points to note:
- **No phase mislabels.** Every leg whose start time had passed was labeled `live`. The pool's phase field can be trusted; the risk is that a live leg goes into a pregame ticket, as happened on the manual path (CLA-635: 156 NBA legs hit 0.846 against a live ask of 0.901).
- **No one-sided books** in the pools: the pool's minimum-price filter removes them. CLA-637 found the one-sided trap on the research-anchor, manual and Dabble paths, so G3 below must also run on those paths.
- **The *PROT price floor is the biggest filter.** If the 96¢ rule (CLA-276/296/635) were enforced, 87% of protected pool rows would go. The number of remaining protected YES legs per slate, not the pool size, is what limits the 500x and 1000x rungs. Under the standing rule, if a safer rung is capped, switch to another player; do not drop to a tighter rung.
- **NFL "Active".** 2,695 NFL rows carry ESPN `Active`, which means the player was listed and then cleared (CLA-370: −5.2 pp vs ask, SE 3.4; a post-hoc shadow lead). Telemetry only.

### 3.3 How far sharp numbers sit from the Kalshi mid, by derivation class and phase (P4)

`dis = (sharp_p − Kalshi mid) × 100`, rows with both values.

| Sharp class | Rows | Sports | Median abs. disagreement (¢) | p90 (¢) | Mean signed (¢) | Rows > 5¢ | Median cache age (min) | Max cache age |
|---|---|---|---|---|---|---|---|---|
| derived team total | 3,784 | all four | 2.5 | 4.6 | −0.6 | 282 | 0.1 | 18.9 |
| spread via ML-margin model | 3,859 | all four | 2.1 | 5.8 | +0.5 | 591 | 0.1 | 18.9 |
| alt total, normal shift | 240 | NBA/NFL/NHL | 1.1 | 1.9 | +1.1 | 4 | 3.1 | 18.9 |
| h2h (quoted) | 259 | all four | 1.3 | 7.7 | −2.6 | 55 | 0.0 | 18.9 |
| props, one-sided over | 185 | NBA | 1.6 | 10.0 | −1.9 | 43 | **119** | **261** |
| spreads exact (quoted) | 4 | NBA/NHL | 21.1 | 24.7 | −21.0 | 4 | 9.9 | 14.5 |

| Phase | Rows | Median abs. (¢) | p90 | > 5¢ | > 10¢ |
|---|---|---|---|---|---|
| pregame | 7,102 | 2.1 | 4.4 | 433 (6.1%) | 25 (0.4%) |
| live | 1,229 | 4.2 | 14.2 | 546 (44.4%) | 231 (18.8%) |

On pregame legs, the derived classes track the Kalshi mid within about 2¢. That is expected, since both price off the same main lines, and it shows the derived number is not independent evidence. On live legs, the sharp number is a snapshot up to 20 min old placed against a moving in-game book. Treating a 10¢ "disagreement" there as an edge would be wrong. **Rule:** a sharp number may act as a veto only if its class is QUOTED, the poll stamp is ≤ 5 min old and the phase is pregame (§5, G7).

### 3.4 Can placed tickets be audited by source?

| Placement path (Dec 25–26 files) | Tickets | Stake | Legs | Legs with `quote_ts` | Legs with `injury_status` | Legs with a bid | File says `protected_picks` |
|---|---|---|---|---|---|---|---|
| Protected path (`D26_PROT_*`, `D26EVE_*`, `D26LATE_*`, `ELYH3Y_backfill`) | 14 | $70.28 | 884 | **0** | **29** | 122 | true |
| Pool/placer path (`D26W*`, `D26_80_*`, `D26_85_*`, `D26_COS089_*`) | 20 | $99.59 | 579 | 579 | 579 | 579 | **false** |
| `BOWL20_*` (Dec 25) | 2 | $1.80 | 40 | 0 | 0 | 40 | false |
| `D26LIVE_PROT_*` | 3 files, `placed: null` | — | 176 | 0 | 0 | 0 | true |

The path that the standing orders require (Protected Picks) is the one with no record of the injury or quote source at placement. On the pool path, YES player props on tickets marked `protected_picks: false` are non-`*PROT` series (for example 9 of 41 legs on `D26W4_100X`). CLA-635 already flagged this compliance issue (362 unprotected YES ticket-legs, Dec 23–26). It is repeated here only because the source-status record is where the check belongs (§6, field `prot_compliant`).

---

## 4. Graded test: do teammate injury news and Kalshi absorption predict leg wins?

### 4.1 Hypothesis (pre-specified before looking at outcomes)

H0: at the decision time D = tip − 60, the Kalshi mid is calibrated for teammates of a player who has fresh ESPN Out/Doubtful news, whether or not the leg's quote has changed since the news.
H1a (unabsorbed): if the quote has not changed since the news, the mid is stale. Teammates' YES floors would be under-priced, giving hit > mid.
H1b (absorbed): if the quote changed after the news, the mid is calibrated.

Primary cells (4 tests, Holm-corrected): {absorbed, unabsorbed} × {YES floor, NO ceiling}, width ≤ 5¢, all prices.

### 4.2 Definitions (exact, implementable)

- **News event** (P5): for an NBA player, the first ESPN snapshot row with tier OUT or DOUBTFUL whose previous row for that player had another tier or was more than 36 h earlier. News time `e` = the ESPN note time if it falls within 24 h before that snapshot; otherwise the snapshot time. The event stays active until the last consecutive OUT/DOUBTFUL row (`run_end`).
- **Fresh teammate news for leg L at D**: an event on the same team with D − 24 h ≤ e ≤ D, `run_end` ≥ D − 6 h, and a different player key from L's player.
- **Absorbed**: L's last Kalshi quote change at or before D (`asof.p1.t`) is ≥ the newest teammate news time. **Unabsorbed**: the quote change is earlier than the news time.
- Width = (ask − bid) at D, in cents. Outcome = the tracker's settled result (`y`).

Everything is known at D. ESPN snapshots run on a coarse cadence, so `e` is an upper bound on the true news time. "Unabsorbed" is therefore conservative: the quote has not moved since at least the time ESPN showed the news.

### 4.3 Results (P7), NBA, Dec 3–26, width ≤ 5¢

All prices:

| Class | Side | n | Games | Hit % | Mid % | Hit − mid (pp) | SE | z | Brier (mid) |
|---|---|---|---|---|---|---|---|---|---|
| none | YES floor | 2,433 | 81 | 82.0 | 81.6 | +0.4 | 0.9 | 0.4 | 0.1423 |
| none | NO ceiling | 4,477 | 81 | 83.4 | 83.5 | −0.1 | 0.7 | −0.1 | 0.1311 |
| unabsorbed | YES floor | 601 | 43 | 80.0 | 81.4 | −1.3 | 2.1 | −0.6 | 0.1509 |
| unabsorbed | NO ceiling | 1,021 | 44 | 83.3 | 82.7 | +0.5 | 1.5 | 0.3 | 0.1328 |
| absorbed | YES floor | 900 | 46 | 80.4 | 82.3 | −1.8 | 1.7 | −1.1 | 0.1543 |
| **absorbed** | **NO ceiling** | **1,683** | **46** | **85.9** | **82.4** | **+3.5** | **1.2** | **2.9** | 0.1143 |

Holm on the four primary cells: absorbed NO, two-sided p ≈ 0.004, is below 0.05/4 = 0.0125. It survives in sample. The other three cells are null.

Price bands (post hoc):

| Band | absorbed YES | absorbed NO | unabsorbed YES | unabsorbed NO | none YES | none NO |
|---|---|---|---|---|---|---|
| mid 0.80–0.99 | −2.6 (1.8), n 551 | +2.6 (1.1), n 1,072 | −0.7 (2.0), n 338 | −0.8 (1.4), n 657 | +0.3 (1.0), n 1,425 | −0.7 (0.6), n 3,020 |
| mid 0.90–0.99 | **−4.8 (2.9), n 171** | **+3.5 (1.0), n 466** | +0.7 (2.1), n 112 | −1.0 (1.5), n 280 | — | — |

Stability and controls (post hoc):
- **Date thirds** (≤ Dec 10 / Dec 11–18 / Dec 19–26): absorbed NO +3.1 (2.0), +4.2 (1.8), +2.9 (2.3). Absorbed YES −3.0 (2.8), −1.4 (2.6), −1.7 (3.3). Unabsorbed NO +0.6, −3.2, +5.3 (it flips).
- **Same quote age, no news.** Is the effect just "the quote changed recently"? Quote change age 60–240 min: no-news NO ceilings +0.1 (0.9, n 2,825), absorbed NO +4.1 (1.4, n 1,266). Quote age 240–720 min: no news 0.0, absorbed +2.0 (1.9). The effect is tied to news, not to quote age. Median time from news to the absorbing quote change: 207 min.
- **By stat (absorbed NO):** points +5.5 (1.9), rebounds +3.8 (2.1), assists +3.5 (1.9), threes +1.4 (1.8). Absorbed YES points floors −5.7 (3.1). Unabsorbed YES points floors −6.8 (3.7).
- **One vs several teammates out (absorbed NO):** one +2.9 (1.3), two or more +4.6 (2.5).

### 4.4 Walk-forward (P8)

For each test date D' with at least 3 earlier dates in the cell: b = the mean residual over earlier dates only; p = clip(mid + b, 0.01, 0.995); ΔBrier = mean[(y − p)² − (y − mid)²], game-clustered.

```
jq -s -c 'def wf(f): (map(select(f))) as $all | ($all|map(.d)|unique) as $dates | [ $dates[] as $D | ($all|map(select(.d < $D))) as $tr | ($all|map(select(.d == $D))) as $te | select(($tr|map(.d)|unique|length) >= 3 and ($te|length)>0) | (($tr|map(.y-.mid)|add)/($tr|length)) as $b | $te[] | (([([.mid+$b,0.995]|min),0.01]|max)) as $p | {d:.d, tok, y, mid, db:(((.y-$p)*(.y-$p)) - ((.y-.mid)*(.y-.mid)))} ] | {n:length, g:(map(.tok)|unique|length), dates:(map(.d)|unique|length), oos_d:(((map(.y-.mid)|add)/length)*1000|round/10), dB:((map(.db)|add)/length*1e5|round/1e5), se:((group_by(.tok)|map(map(.db)|add)|map(.*.)|add|sqrt)/length*1e5|round/1e5)} | .t=((.dB/.se)*100|round/100); map(select(.w<=5)) | {abs_no_90:wf(.cls=="absorbed" and .sd=="no" and .mid>=0.90 and .mid<=0.99), abs_yes_90:wf(.cls=="absorbed" and .sd=="yes" and .mid>=0.90 and .mid<=0.99), tm_yes_pts:wf(.cls!="none" and .sd=="yes" and .m=="player_points"), abs_no_all:wf(.cls=="absorbed" and .sd=="no")}' CLA-646_scripts/nba_news_abs.jsonl
```

| Cell | Test n | Games | Test dates | OOS hit − mid (pp) | ΔBrier | SE | t |
|---|---|---|---|---|---|---|---|
| absorbed NO, all prices | 1,588 | 43 | 12 | +3.5 | −0.00103 | 0.00084 | −1.23 |
| absorbed NO, 90¢+ | 436 | 43 | 12 | +3.2 | −0.00102 | 0.00077 | −1.32 |
| absorbed YES, all prices | 845 | 43 | 12 | — | +0.00119 | 0.00143 | +0.83 (worse) |
| absorbed YES, 90¢+ | 154 | 39 | 11 | −4.9 | +0.00094 | 0.00519 | +0.18 |
| teammate-news YES points floors | 349 | 55 | 12 | −6.5 | −0.00251 | 0.00315 | −0.80 |

The out-of-sample residual keeps its sign (+3.2 to +3.5 pp on absorbed NO ceilings), but the Brier gain is about 1.3 SE. **Verdict: NEWS-ABS-1 is a shadow lead, not a rule.** It agrees with CLA-602, which found big-out teammates' NO ceilings under-priced (shadow, walk-forward t 1.0). It sits in tension with CLA-609 (for high-creation teammates the mid under-applies the vacated usage; walk-forward t 1.5), so the overshoot may be concentrated in non-creators. The next test should split by CLA-609's creator tier.

### 4.5 Caveats

- The tracker logs only legs with model probability ≥ 0.70 and drops Out/Doubtful players (`logger.py:10,83`). The panel is therefore a selected sample, and the news player's own legs are excluded.
- With about 5 ESPN snapshots a day, news times are coarse. A Kalshi quote change after `e` may have been caused by something other than the news. The no-news control at the same quote age is the guard against that.
- 46 game clusters, one sport, 17 dates. NFL, NHL and NCAAB have no injury-tier panel on disk.
- Under the standing orders, player NO ceilings are not used on Kalshi tickets ("No player NO ceiling traps"). The NO side matters here as the mirror evidence that the YES side must not be boosted, and as a possible Dabble under if it is ever promoted.

---

## 5. Specification: source-status gate before placement

Gates run in this order for each leg on each placement path: placer, manual, Dabble build, and research anchors. Each leg gets exactly one decision: **BLOCK**, **SWAP** (same stat and side, a different player; never a tighter rung on the same player), **REQUOTE** (re-read the orderbook, then re-run the gate), **CONFIRM** (a human or the injury feed must confirm before submission), or **PASS**. The probability used to rank legs is the current mid. **This spec never raises a leg's probability.**

### 5.1 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `minutes_to_start` | (scheduled start − now)/60, with start from Kalshi `start_utc`, else Odds API `commence_time` | S1/S2 |
| `phase` | `live` if the pool phase is live or minutes_to_start < 0 | S1/S4 |
| `width_c` | round((side_ask − side_bid) × 100) | S1 |
| `one_sided` | side_bid is null or < 0.30 | S1 |
| `mid` | (ask + bid)/2 if bid ≥ 0.30, else ask | S1 |
| `book_fetch_age_min` | now − the time of the last orderbook read for this market | S1 (new field) |
| `quote_change_age_min` | now − the last time ask or bid changed | S1 (tracker semantics) |
| `sharp_class` | QUOTED (`odds_api_h2h`, `odds_api_spreads:exact`, main totals); DERIVED (`ml_margin`, `derived_team_total`, `normal_shift`); PROPS_ONE_SIDED; NONE | S2 |
| `sharp_poll_age_min` | now − max over sharp books (pinnacle, lowvig, betonlineag, circasports) of `markets[].last_update` for this event and market | S2b |
| `sharp_steam_c` | 100 × (p_devig(snapshot k) − p_devig(snapshot k−1)), signed toward the leg's side; only if the two snapshots are ≤ 10 min apart and both are QUOTED | S2 history (new) |
| `kalshi_move_c` | 100 × (Kalshi mid now − Kalshi mid at snapshot k−1), signed toward the leg | S1 history |
| `steam_unabsorbed_against` | sharp_steam_c ≤ −4 and kalshi_move_c > 0.5 × sharp_steam_c | S1+S2 |
| `espn_snapshot_age_min` | now − the newest ESPN injury snapshot for the team | S3 |
| `player_tier` | OUT / DOUBTFUL / Q_FRESH (note < 24 h) / Q_OLD / PROBABLE / DTD_OTHER / NOT_LISTED / UNVERIFIED; NFL carries the newest status forward across snapshots | S3 (CLA-300/370) |
| `teammate_news` | none / absorbed / unabsorbed (§4.2) | S1+S3 |
| `prot_compliant` | for a YES player prop: series ends in `PROT`, the leg is protected, and the ticket has `protected_picks` true | S1 + ticket |

### 5.2 Gate table

| Order | Gate | Condition | Decision | Evidence (hit vs price) |
|---|---|---|---|---|
| G0 | Compliance | YES player prop and not `prot_compliant`; or Dabble slip ≠ 16 legs; or an NCAAB leg on a live ticket | BLOCK | standing orders |
| G1 | Phase | phase = live, or minutes_to_start < 5, on a pregame ticket | BLOCK | −4.1 pp (CLA-641), −5.5 pp (CLA-635) |
| G2 | No ask | side_ask is null | BLOCK | CLA-577 (off-placer tickets) |
| G3 | One-sided book | bid < 0.30 | BLOCK (treat as a news signal) | 34–80% hit at a 93–97¢ anchor (CLA-637) |
| G4 | Width | width_c > 8 | BLOCK (placer default `--max-spread`) | CLA-461 (width 5¢+ −7.0 pp) |
| G5 | Protected price | protected YES with ask < 0.96 | BLOCK | −6 pp; 0.840 vs 0.892, z −2.33 (CLA-635) |
| G6 | Availability | tier OUT/DOUBTFUL with snapshot ≤ 180 min | SWAP | 63 of 63 NBA 85%+ legs voided (CLA-370) |
| G7 | Unabsorbed steam | sharp_class = QUOTED, sharp_poll_age ≤ 5 min, phase pregame, steam_unabsorbed_against | BLOCK | −8.3% EV at c 0.9, z −3.39 (CLA-640) |
| Q1 | Stale and wide | quote_change_age > 90 min and width_c > 5 | REQUOTE | CLA-629/637/638 |
| Q2 | Book not read | book_fetch_age > 60 s at submission | REQUOTE | process gate |
| C1 | Questionable fresh | tier Q_FRESH with snapshot ≤ 180 min | CONFIRM | 9 of 20 voided (CLA-300); 1 of 8 at placement (CLA-577) |
| C2 | No availability source | player prop with tier UNVERIFIED (no snapshot ≤ 180 min) | CONFIRM | §3.4 record gap |
| C3 | Stale OUT | tier OUT/DOUBTFUL with snapshot > 180 min | CONFIRM (never treat as cleared) | CLA-577 defect list |
| T | Telemetry only | quote_change_age, model age, sharp_class ≠ QUOTED, sharp cache > 60 min, teammate_news, NFL Active | record, do not gate | CLA-182/209/272/461; §3.3; §4 |

What sharp information may do: **veto only (G7)**. It never raises a probability. Derived sharp numbers never veto.

### 5.3 Timing schedule (all PT)

| When | Action | Sources that must be fresh |
|---|---|---|
| Slate build (morning; prewarm `--loop --interval-min 15`) | build the pool; store each Odds API game snapshot under its own timestamped name (no overwrite) so steam can be computed | S2 (poll ≤ 20 min), S1 |
| After the first ESPN snapshot of the day | early placement is allowed (CLA-373: early placement after an injury check is safe; unlisted at tip − 360 rarely voids, 4 of 864) | S3 ≤ 180 min |
| NHL slates | Dabble finalization waits for the goalie/injury reports (~2:30 PM PT) | S3 / goalie source |
| Each ticket, at submission | run G0–G7, Q1–Q2, C1–C3; read the orderbook ≤ 60 s before submit; if a sharp veto is used, the poll stamp must be ≤ 5 min old and two QUOTED snapshots ≤ 10 min apart | S1 ≤ 60 s, S2 ≤ 5 min (only if vetoing), S3 ≤ 180 min |
| From T − 5 min to final | no pregame-ticket legs from that game | S4 |
| After placement | verify fills; write the source-status row for every leg (§6) next to the fill record | — |
| Post-mortem (after settlement) | join outcomes to the stored status rows; report hit − mid by gate and by class; voids by tier | stored rows only |

### 5.4 Leg-type impact

- **Protected star floors (`*PROT YES`).** G5 is the binding filter: 87% of protected pool rows fail it. When a teammate is out and Kalshi has already re-quoted, do **not** raise the star's floor probability, and do not pick that floor *because of* the news (absorbed YES at 90¢+ −4.8 pp, SE 2.9; shadow). Price it at the mid, or skip it if it was only chosen for the news. If the safer rung is at its exposure cap, switch to a different player (standing rule).
- **Right-tail breakouts.** The "teammate out, so a breakout is coming" story is priced and possibly over-priced once the quote has moved (absorbed YES points floors −5.7 pp, SE 3.1). Add no breakout leg on news alone.
- **Independent extreme tail-total or spread boosters.** Most such legs carry derived sharp numbers (99% of NHL sharp-sourced rows are derived). A booster's book check must use a QUOTED alt line with a fresh poll. Otherwise the booster rests on the Kalshi mid and the booster rules (CLA-298/305; tail-total NO 85¢+ lead) alone, with no sharp confirmation claimed.
- **Dabble 16-leg slips.** Apply G1, G6, C1–C3 and G3 to all 16 legs; G3 matters most here because Dabble does not go through the placer's spread filter. If one leg fails, swap in a different player so the slip stays at exactly 16.
- **Combo multiplier efficiency.** A void behaves like proportional removal, so it wastes the multiplier rather than losing the ticket (CLA-398). G6 swaps avoid voids. Removing live-phase and sub-96¢ protected legs shrinks the pool, so the ladder rungs (500x, 1000x) should be built from the PASS set, not padded with BLOCKed legs.
- **Pre-bet and post-mortem audit.** The current pre-bet audit returns BLOCK on every leg (CLA-461), so it carries no signal. Replace its BLOCK with this gate's decision and store the §6 row for every leg. Protected-path tickets currently store no status (§3.4).

---

## 6. Shadow-output schema `cla646.source_status.v1`

One JSON line per (leg, evaluation time). Written beside the pool or fill record, never into production files until approved.

```json
{
  "schema": "cla646.source_status.v1",
  "as_of_utc": "2026-12-28T12:31:00+00:00",
  "path": "placer|manual|dabble|research_anchor",
  "ticket_label": "D28_PROT_500X",
  "ticker": "KXNBAPTSPROT-26DEC28XXXYYY-XXXPLAYER1-10", "side": "yes",
  "sport": "NBA", "leg_type": "prot_yes_floor", "protected": true, "prot_compliant": true,
  "player": "First Last",
  "ask": 0.97, "bid": 0.95, "width_c": 2, "one_sided": false, "mid": 0.96,
  "book_fetch_age_min": 0.4, "quote_change_age_min": 37.0,
  "sharp_class": "QUOTED|DERIVED|PROPS_ONE_SIDED|NONE", "sharp_p": 0.955,
  "sharp_cache_age_min": 6.2, "sharp_poll_age_min": 0.8,
  "sharp_steam_c": -1.0, "kalshi_move_c": -0.5, "steam_unabsorbed_against": false,
  "sharp_gap_c": -0.5, "sharp_veto_eligible": true,
  "espn_snapshot_age_min": 42, "player_tier": "NOT_LISTED",
  "teammate_news": "none|absorbed|unabsorbed", "teammate_news_n": 0,
  "minutes_to_start": 388, "phase": "pregame",
  "decision": "PASS|CONFIRM|REQUOTE|SWAP|BLOCK",
  "reasons": [], "telemetry": ["T_SHARP_NOT_QUOTED"],
  "p_adj_shadow": 0.96,
  "outcome": null, "void": null, "graded_at_utc": null
}
```

`p_adj_shadow` is always ≤ mid. Its only adjustment is the NEWS-ABS-1 shadow haircut of 2¢ on absorbed YES floors, which is for paper scoring only. `outcome`, `void` and `graded_at_utc` are filled at post-mortem.

Prototype: `CLA-646_scripts/cla646_source_status.py`. It holds the `evaluate()` gate function, a pool shadow writer and a `_selftest()` with 11 fixture assertions (PASS, protected under 96¢, fresh OUT → SWAP, stale OUT → CONFIRM, started → BLOCK, one-sided → BLOCK, Q_FRESH → CONFIRM, unabsorbed vs absorbed quoted steam, derived steam ignored, teammate-news haircut). **Not executed.** Before any use, run `python3 CLA-646_scripts/cla646_source_status.py --selftest`.

Pseudocode of the Odds API snapshot history that S2 needs (new; nothing like it exists outside `odds_hist.db`):

```
on each prewarm fetch of sport s at time t:
    write odds_cache/history/game_<s>_<t:%Y%m%dT%H%M%S>.json   # never overwrite
    for each event, market m in {h2h, spreads, totals} and sharp book b:
        p_devig = power_devig(prices)                            # CLA-188: power devig calibrates
        emit {event, m, point, b, poll_ts: last_update, fetch_ts: t, p_devig}
steam(event, m, point, side, now):
    take the latest two fetches k-1, k with fetch_ts gap <= 10 min and poll_ts age <= 5 min
    return 100 * (p_devig_k - p_devig_{k-1}) signed toward side (median across sharp books, >= 2 books)
```

---

## 7. Promotion criteria and ledger

| Item | Status | What would promote it |
|---|---|---|
| G0–G6, Q1–Q2, C1–C3 | process and compliance gates already supported by earlier evidence; this report only orders and combines them | Blaine's sign-off on making the gate binding in the placer and on the manual and Dabble paths (live code is locked) |
| G7 sharp-validity rule (QUOTED + poll ≤ 5 min + pregame) | new; a narrowing of the CLA-640 rule | shadow-log for 10 slates; confirm the share of G7 BLOCKs and the hit − mid of blocked legs; Blaine's sign-off |
| NEWS-ABS-1 (absorbed teammate news: NO ceilings +3.5 pp; YES floors no boost, shadow −2¢) | shadow lead; walk-forward t −1.23 / −1.32 | ≥ 300 new absorbed legs at 90¢+ over ≥ 20 forward slates (untouched; Dec 27+ results stay sealed until Backtest 05 opens them), walk-forward t ≥ 3.0 after Holm across the 4 primary cells, a creator-tier split (CLA-609), and a single-contract paper test first |
| Odds API snapshot history | spec only | needed before any steam rule can be tested on prewarm data |
| Source-status rows on the protected path | spec only | Blaine's approval to add the writer to the placer |

**Multiple-testing ledger entries for this report:** 4 primary cells (§4.1), 10 price-band cells, 18 date-third cells (descriptive), 12 change-age control cells, 16 stat cells, 8 single/multi-teammate cells and 5 walk-forward fits, for 73 looks in total. One primary cell survived Holm in sample; no walk-forward fit reached |t| 1.5.

---

## 8. What was not done

- `data/odds_hist.db` was not opened (this brief forbids any SQLite). That is why no historical book steam was computed from pool-era data. The steam evidence used is CLA-640's and CLA-594's.
- NHL, NCAAB and NFL injury-absorption tests: there is no tier panel on disk for NHL or NCAAB, and NFL voids remain untestable (CLA-370).
- No Dec 27+ outcomes. Pool snapshots from Dec 27–28 were used only for flags and prices.
- The Python prototype was not run.

## 9. Files

- `CLA-646_scripts/pool_legs.jsonl` — 24,577 pool leg-rows with source fields.
- `CLA-646_scripts/nba_out_events.jsonl` — 420 NBA Out/Doubtful news events.
- `CLA-646_scripts/nba_news_abs.jsonl` — 11,364 NBA legs with their absorption class and outcome.
- `CLA-646_scripts/cla646_source_status.py` — gate prototype (unexecuted).
- `CLA-646_scripts/README.md` — field lists and the jq programs P1–P8.
