# CLA-480: Failure-mode and post-mortem review, harvest coverage

Claude Architect worker 5, December 27, 2026, 11:20 PM PT onward. Research only: no bet, RFQ, order, database, production edit, daemon action or commit. Every input row is dated December 26, 2026 or earlier. Programs, outputs and check values are in `research/claude_architect/reports/CLA-480_scripts/README.md`. Python was refused in this runner, so every number comes from inline `jq`.

## 0. Bottom line

1. **Harvest coverage did not cause the losses on our placed tickets, and dropping legs by coverage rescues fewer tickets than dropping legs at random.** On 223 settled Kalshi tickets (Dec 3–26, $415.85 staked), dropping every leg in a coverage-flagged sport rescues 16 tickets against a random-drop expectation of 18.0. It also throws away 2,365 winning ticket-legs to remove 422 misses, and the dropped legs missed 30.9 times *less* than their mids implied. After the three standing research cuts (`*PROT` YES under 96c, standard YES props, NCAAB), the flag rescues 28 against a null of 29.3, and the rescued tickets keep a median of 1.7x. Every coverage version tested fails, which is the third null on this topic after CLA-201 and CLA-291.
2. **The flagged sport we still bet, NHL, is where our legs beat the market.** NHL ticket-legs missed 246 times where the mids implied 283.0 (−37.0), and the gap held in both halves of December (−28.7 early, −8.2 late). Unique NHL legs hit 85.4% against an 84.2% mid (game-clustered z 0.73). The whole December excess of +50.5 misses sits in legs the standing cuts already remove (+124.6). Legs those cuts keep missed 74.0 fewer times than their mids implied, and NHL accounts for 36.9 of that.
3. **The real failure is in the harvester itself, and it got worse on Dec 27.** The two Dec 27 passes added 1,085 threads: 382 NBA, 232 NFL, 471 MLB, and none for NHL, NCAAB or NCAAF. They added no comments. In three passes the harvester has never pulled the newest page for r/HockeyAnalytics, r/fantasyhockey, r/CollegeBasketball or r/CFB. The cause is in `harvest_reddit_alpha.py`, in two parts:
   - It walks subreddits in a fixed order with baseball first.
   - After one failed request it pauses the PullPush source for 10 minutes (`:225`). Every later call in that pass then returns nothing straight away, which skips the rest of the list and the comment fetch (`fetch_comments` stops at the first empty reply, `:595`).
4. **Fixes.** No coverage-based leg rule is proposed; the coverage flag stays annotation-only (zero probability shift, zero rank shift, no veto). The fixes that do raise ticket hit rates are the ones already found, and this panel reproduces them: the 96c `*PROT` floor rescues 23 tickets against a null of 5.8, and the three standing cuts rescue 31 against 12.1. For the harvester, §6 specifies four research-tool fixes (pull order by need, a cursor that resumes the pull list after a pause, a reserved comment fetch, and a health file with a starvation alert). The harvester owner applies these once Blaine has seen them.

## 1. What "harvest coverage" is, and what this review tests

`research/discovery/reddit_alpha/catalog.md:98` is a status table headed "Harvest coverage": threads, high-signal threads (score 12+) and threads with comments, per subreddit. It is not a hypothesis. Earlier briefs made it testable as a **coverage flag**. A sport is flagged as-of a date when either:
- it is UNDER_COVERED: miss share ≥ 5% and coverage-to-miss ratio below 0.25; or
- it has NO_COVERAGE: no high-signal thread.

The flag history comes from CLA-291 stage D, rebuilt per date from threads dated earlier and placed legs settled in the previous 60 days.

| Brief | Question | Verdict |
|---|---|---|
| CLA-201 | Does a coverage-tier logit offset improve leg calibration? | Null (Brier +0.00002 against the mid) |
| CLA-291 | Executed prototype; does an as-of flag offset help? | Null on placed, tracked and Dec 26 legs; harvester pulls baseball first |
| **CLA-480** | Post-mortem: did coverage gaps cause settled ticket losses, and would a coverage rule have rescued tickets without dropping winners? | **Null on both sides; the failure is in the pipeline** |

The review is two-sided:
- **Missed legs:** do flagged legs miss more than their price implies, and would dropping them have turned losing tickets into winners more often than random drops of the same size?
- **Passed winners:** how many winning legs would the same rule drop? Do flagged-sport legs that we did *not* place hit at their price? If they do, a veto would throw away winners.

## 2. Data

| Source | Rows | Window | Use |
|---|---:|---|---|
| `CLA-473_scripts/pl473.jsonl` | 9,481 placed ticket-legs, 232 tickets | Dec 3–26 | placement ask, bid, mid, class, result, stake |
| `CLA-291_scripts/stage_d_flag_history.jsonl` | 32 dates × 6 sports | Nov 9 – Dec 27 | as-of coverage flag and coverage-to-miss ratio |
| `CLA-291_scripts/stage_b_thread_tags.jsonl` | 3,122 threads | harvest of Dec 27 06:33 | sport × market-family thread counts (cell flag) |
| `CLA-286_scripts/s4_trk_flags.jsonl` | 13,193 usable tracked legs | Dec 3–26 | passed-winner universe |
| `CLA-088_scripts/legs_u.jsonl` | 902 graded 16-leg Dabble slip legs | Oct–Dec | Dabble check |
| `reddit_alpha/posts.jsonl`, `state.json`, `harvest.log` | 6,187 threads | harvest of Dec 27 19:55 | pipeline audit |

Conventions:
- The **mid** is the leg probability (standing finding).
- Calibration uses unique legs: the first placement of each ticker and side, with two-sided books only (bid ≥ 30c). There are 4,545 such legs in 334 games.
- Ticket replays use the 223 tickets on which every leg has a mid: 9,027 ticket-legs, 1,321 misses against 1,270.5 expected at the mids.
- Standard errors are clustered by game.
- **Rescued** means the kept set is non-empty, every kept leg hit, and at least one dropped leg missed.
- **Random-drop null** is the expected number of tickets rescued by dropping the same number of legs at random. It is the sum over tickets of Π_{i<m} (k−i)/(n−i), where n is legs, m is misses and k is legs dropped.
- Dollars use plain stakes. A rescued ticket's gross is stake × Π(1/ask kept) × 0.881, using the CLA-473 credit share.

**The flag equals sport identity for the whole window.** On every December date the flag is on for every NHL (1,838 rows), NCAAB (1,084) and NCAAF (6) leg, and off for every NBA and NFL leg. A coverage rule is therefore a sport rule, and within-sport variation cannot be tested. This is the most important structural limit of the topic. §7 turns it into a promotion precondition.

## 3. Missed legs: do flagged legs miss more than their price?

### 3.1 Unique-leg calibration at the mid (`p1_flag_calibration.json`)

| Group | Legs | Games | Hit | Mid | Ask | Hit − mid (pp) | SE | z | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 4,545 | 334 | 86.0 | 86.1 | 87.3 | −0.1 | 0.6 | −0.10 | 0.11426 |
| Flagged | 1,218 | 224 | 83.7 | 84.1 | 85.0 | −0.3 | 1.3 | −0.24 | 0.12780 |
| Unflagged | 3,327 | 110 | 86.8 | 86.8 | 88.1 | 0.0 | 0.7 | 0.04 | 0.10930 |
| Flagged, after standing cuts | 716 | 62 | 85.3 | 84.1 | 85.1 | **+1.2** | 1.6 | 0.73 | 0.11659 |
| Unflagged, after standing cuts | 2,047 | 101 | 89.3 | 87.6 | 88.7 | +1.7 | 0.8 | 2.22 | 0.09201 |
| Flagged, Dec 3–15 | 714 | 135 | 82.6 | 83.8 | 84.6 | −1.2 | 1.9 | −0.59 | 0.13750 |
| Flagged, Dec 16–26 | 504 | 89 | 85.3 | 84.4 | 85.5 | +0.9 | 1.5 | 0.57 | 0.11406 |

- Flagged legs are priced lower (84.1 against 86.8) and hit at their mid. The Brier gap between the groups comes from that lower price, not from miscalibration.
- The early-fold dip (−1.2 pp) is NCAAB. NCAAB is already excluded from live tickets by the standing order.

### 3.2 By sport and NHL class

| Sport | Legs | Hit | Mid | Gap | SE | z |
|---|---:|---:|---:|---:|---:|---:|
| NBA (unflagged) | 3,058 | 87.4 | 87.2 | +0.3 | 0.7 | 0.40 |
| NFL (unflagged) | 269 | 79.9 | 82.8 | −2.8 | 3.8 | −0.75 |
| NHL (flagged) | 717 | 85.4 | 84.2 | +1.2 | 1.6 | 0.73 |
| NCAAB (flagged) | 501 | 81.4 | 83.9 | −2.5 | 2.1 | −1.16 |

| NHL class | Legs | Hit | Mid | Gap | z |
|---|---:|---:|---:|---:|---:|
| PROP_CEILING_NO | 625 | 86.1 | 84.7 | +1.4 | 0.75 |
| ALT_SPREAD_NO | 35 | 71.4 | 80.2 | −8.8 | −1.18 |
| TAIL_TOTAL_NO | 28 | 89.3 | 81.6 | +7.7 | 1.63 |
| TOTAL_FLOOR_YES | 19 | 89.5 | 83.3 | +6.1 | 0.70 |
| MONEYLINE_YES | 7 | 57.1 | 71.6 | −14.5 | −0.75 |

- No NHL `*PROT` YES or standard YES props were placed (one standard YES leg aside). NHL exposure is almost entirely NO ceilings, which hit above their mids.
- NHL alt-spread NO (35 legs, −8.8 pp) is the one weak NHL cell. It is too small to act on, and it matches the CLA-452 finding that spread NO fails late. It is a watch item, not a coverage effect.

### 3.3 Cell flag: sport × market family with no high-signal thread (`nhc == 0`)

- 381 unique legs have no 12+ thread for their sport and family. They hit 81.4% against an 83.7% mid (−2.3 pp, z −0.90).
- 372 of the 381 are NCAAB. The other 9 (NHL and NCAAF moneylines) hit 66.7% against a 70.3% mid.
- The cell flag is therefore the NCAAB exclusion with a different label.

### 3.4 Ticket-leg misses against the mid, by sport and standing cut (`p5_miss_attribution.json`, `p7_fold_excess.json`)

| Sport | Cut by the standing rules? | Fold | Ticket-legs | Misses | Expected at mid | Excess |
|---|---|---|---:|---:|---:|---:|
| NBA | yes | Dec 3–15 | 341 | 84 | 49.9 | **+34.1** |
| NBA | yes | Dec 16–26 | 2,120 | 346 | 284.5 | **+61.5** |
| NBA | no | Dec 3–15 | 637 | 74 | 82.2 | −8.2 |
| NBA | no | Dec 16–26 | 2,671 | 298 | 323.4 | −25.4 |
| NFL | yes | Dec 16–26 | 222 | 62 | 39.1 | **+22.9** |
| NFL | no | Dec 16–26 | 249 | 35 | 38.5 | −3.5 |
| NCAAB | yes (all) | both | 1,040 | 176 | 169.8 | +6.2 |
| NHL | no | Dec 3–15 | 1,107 | 153 | 181.7 | **−28.7** |
| NHL | no | Dec 16–26 | 638 | 93 | 101.2 | **−8.2** |
| All | | | 9,027 | 1,321 | 1,270.5 | +50.5 |

- The legs the standing cuts remove carry +124.6 excess misses. The legs they keep carry −74.0, of which NHL is −36.9.
- The best-covered sport (NBA, 97 high-signal threads now) carries the largest excess; the thinnest-covered sport we still bet (NHL, 3 high-signal threads) carries the largest deficit.
- Coverage tracks where research attention went, not where legs fail. A plausible reading, which this review does not test: rich NBA research produced more aggressive sub-96c `*PROT` and standard YES floors. That is a selection effect, the same one CLA-460 and CLA-468 describe.

### 3.5 Dollars, sole-miss killers and Dabble

- **Dollars lost** on losing tickets, split equally over each ticket's missed legs: NBA $296.33, NHL $60.07, NCAAB $32.61, NFL $24.34 ($413.35 in total).
  - NHL's share of dollars (14.5%) is below its share of ticket-legs (19.4%).
- **One-miss tickets** (12): the sole miss was an NBA `*PROT` YES under 96c on 5, an NBA standard YES on 2, NCAAB on 2, an NBA NO ceiling on 1 and an NHL NO ceiling on 2.
  - The standing cuts already cover 9 of the 12.
  - The two NHL killers are NO ceilings that no rule, coverage-based or otherwise, flags.
- **NHL-only-miss tickets** (8: SAa, MGa, QRa, R2, K10b, JAa, MFa, MAa). These are the tickets an NHL veto would rescue.
  - Removing their 12–20 NHL legs leaves multipliers of 1.9x–6.5x.
  - That is a $5 ticket shrunk to a near-even-money bet, not a protected ladder rung.
- **Dabble** (902 graded legs from slips logged at 16 legs):

  | Sport | Legs | Hit | Mean claimed p |
  |---|---:|---:|---:|
  | NHL (flagged) | 402 | 70.1 | 69.9 |
  | NBA | 462 | 63.6 | 65.6 |
  | NFL | 38 | 71.1 | 72.9 |

  - NHL Dabble legs are the only group at or above their claimed probability. The thin-coverage sport is not the Dabble accuracy problem either.
  - Of 13 slips with exactly one graded miss, 4 had that miss on an NHL leg. NHL's 45% share of legs predicts about 5.8, so NHL is not over-represented.

## 4. Passed winners: what a coverage rule would throw away

### 4.1 Ticket replays (`p2_ticket_counterfactuals.json`, 223 tickets)

| Rule | Tickets affected | Emptied | Legs dropped | Misses dropped | Winners dropped | Excess misses in dropped legs | Rescued | Random-drop null | Rescued gross |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HC_FLAG (flagged sport) | 134 | 24 | 2,787 | 422 | 2,365 | −30.9 | **16** | 18.01 | $48.30 on $20.89 |
| HC_NHL | 124 | 0 | 1,747 | 246 | 1,501 | −37.0 | **8** | 8.19 | $36.57 on $9.89 |
| HC_CELL0 (no 12+ thread in sport × family) | 87 | 6 | 918 | 156 | 762 | +3.8 | 4 | 3.50 | $22.31 on $4.20 |
| HC_CER10 (flag and ratio under 0.10) | 87 | 5 | 1,420 | 240 | 1,180 | +14.4 | 5 | 7.10 | $19.60 on $6.59 |
| *Reference:* NCAAB | 90 | 6 | 1,040 | 176 | 864 | +6.2 | 4 | 3.49 | $22.31 on $4.20 |
| *Reference:* `*PROT` YES under 96c | 79 | 2 | 1,733 | 310 | 1,423 | +80.8 | **23** | 5.82 | $232.00 on $64.98 |
| *Reference:* standing cuts (all three) | 209 | 9 | 3,725 | 668 | 3,057 | +124.6 | **31** | 12.10 | $305.04 on $77.68 |
| Standing cuts + HC_FLAG | 217 | 31 | 5,470 | 914 | 4,556 | +87.6 | 54 | 36.05 | $326.36 on $111.66 |

After the standing cuts (214 tickets with a leg left, 32 of them already clean):

| Rule | Legs dropped | Misses | Winners dropped | Excess | Rescued | Null | Emptied | Median kept multiplier of rescued |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| HC_FLAG (= HC_NHL here) | 1,745 | 246 | 1,499 | −36.9 | 28 | 29.34 | 22 | 1.7x |
| HC_CELL0 | 15 | 6 | 9 | +1.1 | 0 | 0.00 | 0 | – |

Readings:
- Every coverage rule rescues at or below its random-drop null. A rule that only shortens tickets rescues about as many as the null, so these rules carry no information about which legs fail.
- The references show what a working rule looks like. The 96c floor rescues 4.0 times its null and drops legs with +80.8 excess misses.
- Adding the coverage flag on top of the standing cuts adds 23 rescues against a null increment of 23.95. It also adds 22 emptied tickets, and only $21.32 of gross on $33.98 more stake.
- The rescued tickets are worthless as ladder tickets. The 16 HC_FLAG rescues keep a median of 2.2x (largest 9.5x), and the 28 post-cut rescues a median of 1.7x. None would have reached a 50x rung.

### 4.2 Tracked universe (`p3_universe_passed_winners.json`)

Tracked legs with a tight last quote, ask 0.85 up to 0.98, settled by Dec 26:

| Group | Legs | Games | Hit | Mid | Gap | SE | z | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 13,193 | 879 | 90.1 | 90.0 | +0.1 | 0.3 | 0.42 | 0.08797 |
| Flagged sports | 6,943 | 767 | 90.2 | 90.2 | 0.0 | 0.5 | 0.06 | 0.08679 |
| Flagged, not placed | 6,476 | 765 | 90.4 | 90.3 | +0.1 | 0.5 | 0.12 | 0.08570 |
| Flagged, placed | 467 | 174 | 88.4 | 88.8 | −0.4 | 1.7 | −0.22 | 0.10198 |
| NHL (player points) | 1,092 | 107 | 90.1 | 89.2 | +0.9 | 1.1 | 0.78 | 0.08849 |
| NCAAB | 5,851 | 660 | 90.3 | 90.4 | −0.1 | 0.5 | −0.24 | 0.08647 |

- The 6,476 flagged-sport legs we passed on hit exactly at their mids. A coverage veto at the selection stage would discard calibrated winners at the market's rate, with no accuracy gain to offset the lost supply.
- This matches CLA-291: our weak NCAAB record is a selection effect in our picks, not a market error in thin sports.

### 4.3 Walk-forward offset (`p4_walkforward_offsets.jsonl`)

A shrunk shift, Σ(y − mid) / (n + 200), fitted on legs placed before each date and scored on that date:

| Group | Test legs | Dates | Brier, mid | Brier, shifted | ΔBrier | SE | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Flagged | 952 | 11 | 0.12909 | 0.12977 | +0.00068 | 0.00037 | 1.85 (worse) |
| Flagged, after cuts | 572 | 9 | 0.11570 | 0.11588 | +0.00019 | 0.00019 | 0.97 (worse) |
| Unflagged | 3,204 | 15 | 0.10813 | 0.10828 | +0.00015 | 0.00010 | 1.50 (worse) |
| Unflagged, after cuts | 1,766 | 11 | 0.09303 | 0.09283 | −0.00020 | 0.00015 | −1.35 |

- The flagged shift loses to the raw mid out of sample.
- The only Brier gain is a +1.5 pp lift on *unflagged* legs after the cuts. It is the known "kept legs beat their ask" effect, has nothing to do with coverage, and is not significant (z −1.35).

## 5. The failure that is real: the harvester starves the thin sports

### 5.1 What changed since the Dec 26 snapshot (`p0_snapshot_diff.json`)

| Sport | Threads now | 12+ now | With comments | New threads since Dec 26 6:19 PM | New 12+ | New with comments |
|---|---:|---:|---:|---:|---:|---:|
| MLB | 1,478 | 159 | 23 | +471 | +31 | 0 |
| NBA | 1,320 | 97 | 13 | +382 | +16 | 0 |
| NFL | 536 | 35 | 1 | +232 | +13 | 0 |
| NHL | 179 | 3 | 0 | **0** | 0 | 0 |
| NCAAB | 107 | 2 | 0 | **0** | 0 | 0 |
| NCAAF | 78 | 0 | 0 | **0** | 0 | 0 |

(These use the harvester's own subreddit tags. Totals: 6,187 threads, 474 at 12+, 1,085 new.)

### 5.2 Harvester mechanism, from the logs and `harvest_reddit_alpha.py`

| Pass ended (PT) | New PullPush | New Firecrawl | Comments | Where PullPush paused |
|---|---:|---:|---:|---|
| Dec 26 18:19 | 534 | 1,068 | 40 | after r/nbadiscussion (17:48), resumed later in the pass |
| Dec 27 06:33 | 192 | 0 | 0 | after r/fantasybaseball 503s (06:32), i.e. 3rd subreddit |
| Dec 27 19:55 | 893 | 0 | 0 | after r/HockeyAnalytics 503 and four 429-class retries (19:54) |

1. **Fixed order.** `SUBREDDITS` (`:60–75`) lists the baseball subreddits first, then NBA, then NFL. The two hockey subreddits come 9th and 10th, and r/CollegeBasketball and r/CFB 13th and 14th. `run_pass` walks them in that order (`:711`).
2. **One pause ends the pass for everything after it.** `PullPush.get` sets `blocked_until = now + 600` after four failed tries (`:224–226`) and returns `None` immediately while blocked (`:200`). A pass takes 15–20 minutes, so a pause in the middle skips every later subreddit's backfill and newest page, the core-subreddit queries and the global queries.
3. **Comments stop with it.** `fetch_comments` runs after the listings and stops at the first `None` (`:595`). Both Dec 27 passes fetched 0 comments. `comments_done` still holds the 40 threads from Dec 26.
4. **Firecrawl does not fill the gap.** `fc_query` skips a query repeated within `refresh_days=3`. The last Firecrawl site jobs ran Dec 26 at 18:03, so both Dec 27 passes added 0 Firecrawl threads.
5. **Result in `state.json`.** There is a `pp:<sub>:head` job, recording a pull of the newest page, for the first eight subreddits only. r/HockeyAnalytics, r/fantasyhockey, r/CollegeBasketball and r/CFB each have a single backfill job with a null timestamp: three passes, never a fresh page.

### 5.3 Why this matters even though the flag is null

The coverage flag is null as a betting signal, so this starvation costs no hit rate today. It does cost research throughput:
- The reading backlog in flagged sports is 6 threads (CLA-291 `read_next`: ranks 1–6 are 2 NCAAB and 4 NHL, including an r/hockeygoalies thread from Dec 25).
- A brief that wants NHL practitioner ideas on goalie confirmation or NO-ceiling risk has nothing new to read.
- The harvester keeps adding MLB threads in the off-season.

The fix is cheap (§6.1) and touches only a research tool.

## 6. Implementable output

### 6.1 Harvester fixes (research tool; spec only, not applied)

These change `research/discovery/reddit_alpha/harvest_reddit_alpha.py`, a research harvester that does not feed any live model. They are written as a spec because this brief may not edit code. The harvester owner applies them after Blaine has seen them.

**F1, need-ordered pulls.** Order the subreddits by the CLA-291 stage A need weight, flagged sports first, instead of by insertion order.

```
need(sport) = min(10, miss_share(sport) / max(cov_share(sport), 0.01))   # CLA-291 stage A, 60-day window
order       = sorted(subs, key=lambda s: (-flag_rank(sport_of(s)), -need(sport_of(s)), s))
flag_rank   = 2 if NO_COVERAGE, 1 if UNDER_COVERED, 0 otherwise
```

On the Dec 27 values this puts NCAAF, NHL and NCAAB subreddits first, then NBA, NFL and MLB.

**F2, resume cursor after a pause.** When PullPush pauses, record the skipped subreddits, and start the next pass with them.

```python
def run_pass(args, st, posts):
    pp = PullPush(min_gap=args.pp_gap)
    subs = need_ordered(args.subs.split(",") if args.subs else list(SUBREDDITS), st)
    pending = st.get("pp_pending") or []                      # skipped last pass
    subs = pending + [s for s in subs if s not in pending]
    skipped = []
    for sub in subs:
        if pp.blocked():                                     # new: blocked_until > now
            skipped.append(sub)
            continue
        ... existing backfill + head pull ...
    st["pp_pending"] = skipped                               # resume here next pass
    st.setdefault("health", []).append(health_rows(subs, skipped, stats))
```

**F3, reserved comment fetch.** Fetch up to `--comments` threads *before* the listings, taking the unread high-signal threads in flagged sports first (CLA-291 `read_next` order). A thread already in `comments_done` with no comments is not retried.

**F4, Firecrawl refresh for flagged sports.** Use `refresh_days = 1` for subreddits of flagged sports and keep 3 elsewhere. The six core sports only: soccer, tennis and MMA subreddits stay out of every priority list.

**F5, health file and starvation alert.** Write one row per subreddit per pass to `research/discovery/reddit_alpha/harvest_health.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `pass_at` | ISO time PT | pass end |
| `sub`, `sport` | string | subreddit and core sport tag (`other` for non-core) |
| `flag` | `NO_COVERAGE` / `UNDER_COVERED` / `OK` | as-of CLA-291 flag at pass start |
| `order_rank` | int | position in the pull order |
| `head_pulled` | bool | newest page fetched this pass |
| `backfill_pages` | int | backfill pages fetched |
| `new_threads`, `new_hi`, `new_comments` | int | added this pass (score 12+ for `new_hi`) |
| `skipped_reason` | `pp_paused` / `pp_http` / `null` | why the subreddit was not pulled |
| `alert` | `HARVEST_STARVED` / `null` | set when a flagged sport's subreddits have `head_pulled = false` in two consecutive passes |

Acceptance test for F1–F5: run three consecutive passes, then check `harvest_health.jsonl`. Every flagged-sport subreddit should have `head_pulled = true` at least once, there should be no `HARVEST_STARVED` row after the second pass, and `new_comments` should be above zero in at least two passes.

### 6.2 Leg and ticket annotation (unchanged from CLA-291; no betting effect)

Keep the CLA-291 reader contract: every placed-leg annotation carries `hc_flag`, `hc_cer`, `hc_nhc_cell`, `hc_p_shift_logodds = 0.0`, `hc_rank_shift = 0` and `hc_veto = false`.
- `annotate_ticket` must not change the count, order or any field of the legs.
- `annotate_dabble_slip` must take and return exactly 16 legs.
- The lints `YES_PROP_NOT_PROT` and `OUT_OF_SCOPE_SPORT` stay advisory strings for the pre-bet audit.
- Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. If a safer ceiling rung is at its exposure cap, switch players; never drop to a tighter rung.

Post-mortem shadow row, appended once per settled slate to `research/claude_architect/reports/CLA-480_scripts/shadow_hc_postmortem.jsonl` by whoever runs the next replay:

```json
{"slate": "2026-12-26", "tickets": 0, "flag_legs": 0, "flag_miss": 0, "flag_exp_mid": 0.0,
 "unflag_legs": 0, "unflag_miss": 0, "unflag_exp_mid": 0.0,
 "hc_flag_rescued": 0, "hc_flag_null": 0.0, "hc_flag_winners_dropped": 0,
 "p96_rescued": 0, "p96_null": 0.0, "flag_constant_by_sport": true, "use": "ANNOTATION_ONLY"}
```

### 6.3 Promotion criteria for any coverage-based leg rule

A coverage rule may be proposed to Blaine only if all of these hold. Today the first condition fails, so nothing is proposed.

1. **Separable from sport.** Within at least two core sports, the flag is on for at least 10 settlement dates and off for at least 10 in the test window. Without within-sport variation the rule is a sport veto, and must be argued as one.
2. **Beats the random-drop null** at the ticket level by at least 2x, with at least 10 rescued tickets whose kept multiplier is 5x or more.
3. **Passed-winner check.** Unplaced legs in the flagged cells hit at least 2 pp under their mid (tracked universe, game-clustered z ≤ −2). Otherwise the rule drops calibrated supply.
4. **Incremental after the standing cuts:** rescues exceed the null increment by z ≥ 2.
5. **Forward:** a forward t-stat of at least 3.0 on an untouched holdout of games from Dec 27 onward, graded only after this research is frozen, with every tested version counted in the ledger (12 versions from this brief, `multiple_testing_ledger.jsonl`).
6. **Blaine's sign-off** before anything touches live tickets, Dabble slips or live model code.

## 7. Red team (Maya) and limits

- **Look-ahead on the harvest.** The as-of flag counts threads *dated* before each date, but they were *harvested* on Dec 26–27. That can only make the flag look better informed than it was, and it is still null.
- **Sport identity.** Every coverage test here is a sport test (§2). The NHL result (+1.2 pp unique, −37.0 ticket-leg excess) is a property of the NHL NO-ceiling class we placed, not evidence that thin coverage helps. "Prefer thin-coverage sports" is not a finding.
- **Reuse.** Ticket-leg counts weight a leg by its number of copies. The unique-leg table (§3.1) is the calibration evidence, and the ticket tables are the counterfactual evidence. Both point the same way.
- **Small cells.** NHL alt-spread NO (35 legs), NHL moneylines (9) and NCAAF (6) are too small to act on.
- **Dabble.** The slip legs come from logged 16-leg slips. Only 33 slips have all 16 legs graded, so slip-level rates are not reported. Leg-level rates are.
- **Window.** The placed panel covers Dec 3–26 (23 slates). The flag history starts Nov 9, but placed-leg detail with mids starts Dec 3.
- **Consistency checks.** The panel reproduces CLA-473 p1 (4,545 legs, hit 86.0, mid 86.1), p2 (`*PROT` under 96c: 23 rescued against 5.82) and p11 (13,193 tracked legs, 90.1 against 90.0).

## 8. Devon / Sora hand-off

- **Devon:** nothing to build on the betting side. If the harvester owner takes F1–F5, the acceptance test in §6.1 is the deliverable.
- **Sora (open exploration):** NHL alt-spread NO is the only weak NHL cell (−8.8 pp on 35 legs). It ties to CLA-452's spread-NO-fails-late finding. It is a candidate for a shadow tally, not a rule.
- **Mirror (EE² axis 3):** the best-covered sport carries the excess misses, through the cut classes. The research priority that follows is the existing one: enforce the 96c `*PROT` floor and keep standard YES props and NCAAB off tickets. It is not more Reddit coverage.
