# CLA-659: Live and sharp-market integration, reverse-engineered top traders

Author: Claude (Chief Quant and Pre-Live Auditor). Written 2026-12-28, 06:36 to 07:05 PT.
Reference section: `research/discovery/external_models_gap_audit_2026-12-23.md` lines 47–50 (the "88M" wallet, Swisstony, Kalshi aggregate flow). Follows CLA-195 (walk-forward validation of the same section) and CLA-285 (implementation prototype).
Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. This is research, spec and shadow prototype work. I placed no bets and sent no RFQs. I opened no database, edited no production file, ran no git command that changes state, and read no secret. I read no result for a game on or after Dec 27, 2026.

---

## Executive summary

1. **The top traders' buy rules still do not boost anything.** Two checks were new in this run. CLA-285's "*PROT YES when the sportsbook agrees" boost relied on the book close, which comes about 3 hours after placement. Rebuilt from the **opening line only** (as-of, about 12 hours before tip), it is null. Legs where the book agrees went 23 of 26 (88.5%); the rest went 250 of 283 (88.3%). The "88M" stale-quote snipe also fails: the book moving toward our side after the open does not predict hits (z 0.6, an upper bound that uses look-ahead).
2. **One new veto lead uses only as-of data.** I priced every Kalshi NBA prop rung from the book's **opening main line**, by inverting a negative binomial. Its dispersion and a logit shift were fitted on tracked legs from Dec 15–20 and then frozen. Placed **\*PROT YES legs at 90c+ where this book probability is at least 3 pp under the ask** hit **89 of 113 (78.8%, ask 93.1c)**. The rest hit **184 of 196 (93.9%, ask 93.8c)**. The gap is −15.1 pp (game-clustered SE 4.6, z −3.3, 30 games).
3. **The veto holds in every slice I could cut.** It holds on Dec 21, Dec 23 and the Dec 26 forward day (27 of 32 against 50 of 53). It holds in all four stat families and within a fixed distance from the main line (z −3.3). It holds on legs where the book did not later move against us (z −3.0). On tracked tight legs it holds for NO ceilings (28 of 36 at a 91.6c mid, against 704 of 751) and for standard YES (z −1.7). **It does nothing at 96c+**: those legs went 71 of 71 either way. Its value is inside **90–96c: 68 of 92 (73.9%) vetoed, against 134 of 146 (91.8%) kept.**
4. **As a probability, the as-of book does not beat the Kalshi mid.** Walk-forward Brier on 3,693 tracked legs is +0.0018 (SE 0.0017); at 90c+ (1,163 legs) it is −0.00013 (SE 0.00073). The mid stays the leg probability of record. The book is useful only as a disagreement veto, never as a boost.
5. **Integration spec (section 5).** The gates run in a fixed order, and the first one that fires decides:
   - standing rules;
   - in-play, with the phase recomputed at submit;
   - injury or status news newer than the Kalshi quote: hold;
   - a stale, wide or one-sided quote: re-quote;
   - book steam against us of 4 pp or more that the Kalshi mid has not absorbed: block;
   - the as-of book veto: shadow only.

   Every missing input yields NOT_EVALUATED, never PASS. Steam freshness comes from diffing successive Odds API polls, not from the cache file's mtime or `last_update`.
6. **Nothing is promoted.** VT-659-1 is pre-registered with frozen parameters (section 8). It needs a forward window after Blaine unseals Dec 27+ results: at least 120 vetoed legs and a game-clustered t of −3.0 or stronger. Standing rules are unchanged:
   - Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
   - Dabble slips have exactly 16 legs.
   - A capped safer ceiling rung means switching to a different player, never moving to a tighter rung.
   - Stakes are in dollars.

---

## 1. What was verified and what was not

| Claim | Status |
|---|---|
| Every E1–E4 number in section 3 | **Verified**: produced by the Python scripts in `CLA-659_scripts/` in this session. Python ran here, unlike in the parallel runner |
| The as-of book was available before each decision | **Verified for placed Dec 21–25 legs**: open snapshot ≤ ticket time; 47 graded legs failed the check and were dropped. **Assumed for Dec 26 placed legs**, which carry no ticket time. The open is about 12 h before tip, and Dec 26 placements are not known to be earlier than that |
| Code behaviour of `prewarm_pool.py` and `fast_parlay_placer.py` (section 6) | **Verified by reading the files** at 06:45 PT, Dec 28 (1,290 and 1,116 lines). Other agents edit these files, so line numbers refer to that state |
| Odds API cost per poll and the fit to a 5M-credit plan (section 5.5) | **Not verified**. Taken from the repo note `research/FREE_ODDS_SOURCES.md:225-243`; whether a 5M plan is active is unknown here |
| Mechanism behind the veto (section 4) | **Hypothesis** |
| Ticket-level effect (E3) | Verified on settlement-style outcomes from `CLA-177_scripts/tl.jsonl`; cash-outs are not modelled |
| NHL, NFL, NCAAF, MLB props and tail totals | **Not tested**; no as-of prop book is extracted for them except NHL (`CLA-284_scripts/book_props_nhl.jsonl`, not used in this run) |

---

## 2. Where the topic stood

From CLA-195 and CLA-285 (memory notes and reports):

| Rule from the reference | Verdict before this run |
|---|---|
| R1 50–70c entry band (88M) | Null: −0.3 pp on 2,513 tight legs; the sign flips by sport and window |
| R2 exclude under 30c | No bias at the mid; only 12 of 7,670 placed legs were under 30c, so the rule is moot |
| R3 book − Kalshi ≥ 3 pp (Swisstony), NCAAB lines and NBA props | Rejected: the Kalshi mid beats the DK close; on props 30 legs +1.2 pp (SE 6.6) |
| R3b NCAAB tail totals with book ≥ ask | Closed: +4.2 with the close, −0.1 (SE 2.3) with the open, so the lead was look-ahead |
| R3c *PROT YES 90–96c, keep when book close ≥ ask | Shadow lead with look-ahead: 81 of 85 against 106 of 130; Dec 26 25 of 27 against 43 of 50 |
| R4 NO over YES, R5 conviction stakes, R6 probe-then-maker | Rejected or untestable: no taker-side tape, and no combo was quoted twice |

From the live and sharp sub-index (CLA-586 to CLA-652), which this spec builds on:
- Kalshi steam is absorbed by the current mid (CLA-635), and book steam passes through to it (CLA-594, CLA-607, CLA-638).
- Unabsorbed steam of 4c or more against our side blocks a leg (CLA-640).
- Injury news is already priced but works as a re-quote trigger; Kalshi lags ESPN by 10–20 minutes (CLA-114).
- A quote older than 90 minutes needs a re-quote (CLA-629, CLA-607).
- Books with a bid under 0.30 are a trap (CLA-637).
- In-play legs hit about 85% whatever the ask (CLA-644), so the phase must be recomputed at submit (CLA-651).
- The pool's `sharp_age_min` is the cache file's mtime (CLA-635).
- The steam gates are blind on about half of NBA and NHL legs and all NFL legs (CLA-650).
- The prewarm injury gate fails open on None (CLA-650).

---

## 3. New evidence (this run)

Inputs, all JSONL extracts saved by earlier briefs:
- `CLA-285_scripts/book_rows_nba.jsonl`: Odds API NBA prop rows, open and close, power devig `pw2`. These came from CLA-284's parquet decode; the open has 10,043 rows, mostly two-way main lines, about 12.1 h before tip.
- `CLA-285_scripts/legs_book_nba.jsonl`: 21,366 tracked and placed NBA prop legs with results.
- `legs_book_nba_p26.jsonl`: 288 placed legs from Dec 26.
- `CLA-177_scripts/tl.jsonl`: placed ticket-legs.

### 3.1 E1: book probability from the opening line (`asof_book_inversion.py`)

**Definition.**
1. For each player, date and stat family, take the open two-way main rung `n0` whose power-devigged `p0 = P(X ≥ n0)` is closest to 0.5 (ties go to the rung with more books).
2. Assume X ~ NB(mean μ, size r_fam). Solve μ by bisection so that `P(X ≥ n0) = p0`.
3. Our-side probability at the leg rung N: `p_raw = P(X ≥ N)` for YES, or `1 − P(X ≥ N)` for NO.
4. Apply a calibration `pinv = σ(logit(p_raw) + shift_side)`.

**Fit.** Only tracked tight legs (width ≤ 5c) from Dec 15–20 were used. The sizes r were chosen from the grid {2…512} by Brier, then frozen:

| Fit item | Points | Rebounds | Assists | Threes |
|---|---:|---:|---:|---:|
| NB size r | 8 | 48 | 512 | 512 |
| Training legs | 529 | 572 | 378 | 493 |

The logit shifts, fitted on the same window, are YES −0.2484 and NO +0.2724.

Coverage: 8,354 of 20,887 graded legs have an open main line, and 453 legs were dropped as ambiguous (a name key shared by two players). Among placed *PROT legs at 90c+ from Dec 21–26, 310 of 349 are covered.

**Walk-forward scoring on tracked tight legs, Dec 21–26.** Brier differences are date-clustered.

| Slice | Legs | Hit | Mid | pinv | Brier mid | Brier pinv | pinv − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 3,693 | 82.9% | 82.7 | 84.2 | 0.13527 | 0.13707 | +0.00180 (0.00171) |
| Ask 90c+ | 1,163 | 92.35% | 92.4 | 93.4 | 0.07060 | 0.07047 | −0.00013 (0.00073) |
| Standard YES | 1,366 | 81.7% | 82.3 | 80.3 | 0.14485 | 0.14502 | +0.00016 (0.00158) |
| NO ceilings | 2,327 | 83.6% | 83.0 | 86.4 | 0.12965 | 0.13240 | +0.00275 (0.00188) |
| 50/50 logit blend with mid (not tuned) | 3,693 | | | | | | +0.00023 (0.00089) |

**Verdict:** as a probability, the as-of book ties or loses to the mid. This matches CLA-284 and CLA-285 on the close.

**Reliability (E4, same test set).**

| Bin | Mid n | Mid pred | Mid hit | pinv n | pinv pred | pinv hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.80–0.85 | 634 | 82.5 | 80.9 | 590 | 82.6 | 79.0 |
| 0.85–0.90 | 760 | 87.4 | 87.4 | 718 | 87.6 | 84.3 |
| 0.90–0.93 | 538 | 91.5 | 91.6 | 479 | 91.4 | 90.6 |
| 0.93–0.96 | 280 | 94.3 | 93.6 | 467 | 94.5 | 92.1 |
| 0.96–1.00 | 141 | 96.7 | 95.7 | 286 | 97.4 | 94.1 |

The mid is calibrated within 1 pp in every bin from 85c up. The inverted book is 1–3 pp overconfident in the same bins.

### 3.2 E1: CLA-285's boost rebuilt from as-of data

Placed *PROT YES legs at 90c+, one row per unique leg:

| Window | Book ≥ ask | Rest | Book ≥ 3 pp under ask |
|---|---|---|---|
| Dec 21–25 | 13 of 16 (81.3%, ask 92.5) | 183 of 208 (88.0%, ask 93.2) | 62 of 81 (76.5%, ask 92.5) |
| Dec 26 forward | 10 of 10 (ask 92.9) | 67 of 75 (89.3%, ask 94.8) | 27 of 32 (84.4%, ask 94.7) |
| Pooled | 23 of 26 (88.5%) | 250 of 283 (88.3%) | 89 of 113 (78.8%) |

**The boost side is null once the book is as-of. CLA-285's +13.8 pp split came from the close.** The veto side, where the book sits 3+ pp under the ask, is the only part that survives. CLA-285 had already defined that bucket: it went 11 of 16 on the close in-sample and 13 of 13 forward, so the close version pointed the other way.

### 3.3 E2: robustness of the veto (`e2_veto_checks.py`)

Veto rule: `pinv ≤ ask − 0.03`. Placed *PROT YES at 90c+, Dec 21–26, unique legs; standard errors are clustered by game.

| Slice | Vetoed | Kept | Difference (SE), z |
|---|---|---|---|
| Pooled | 89 of 113, 78.8%, ask 93.1, hit − ask −14.4 (4.3) | 184 of 196, 93.9%, ask 93.8, +0.1 (1.3) | −15.1 (4.6), **−3.32** |
| Ask 90–93c | 43 of 56, 76.8%, ask 90.9 | 65 of 71, 91.5%, ask 91.1 | −14.8 (7.0), −2.11 |
| Ask 93–96c | 25 of 36, 69.4%, ask 93.8 | 69 of 75, 92.0%, ask 93.9 | −22.6 (9.9), −2.29 |
| Ask 96c+ | 21 of 21 | 50 of 50 | 0 |
| Rung 1.0–1.5 SD below the open mean | 67 of 89 (75.3%) | 118 of 127 (92.9%) | −17.6 (5.3), −3.32 |
| Book did not later move ≥ 2 pp against us | 85 of 107 (79.4%) | 162 of 173 (93.6%) | −14.2 (4.7), −3.00 |
| Veto from the **close** main line instead (look-ahead) | 92 of 112 (82.1%) | 181 of 197 (91.9%) | −9.7 (4.6), −2.11 |

The veto is stronger with the open than with the close. Look-ahead does not explain it.

By date (vetoed hits/legs against kept hits/legs):
- Dec 21: 28 of 37 against 59 of 62.
- Dec 22: 4 of 5, nothing kept.
- Dec 23: 28 of 36 against 59 of 63.
- Dec 25: 2 of 3 against 16 of 18.
- Dec 26: 27 of 32 against 50 of 53.

By stat family:

| Family | Vetoed | Kept | Note |
|---|---|---|---|
| Points | 33 of 42 | 8 of 8 | With r = 8 the lower tail is fat, so most points floors are vetoed. In practice this is close to "no points *PROT floors at 90–96c" |
| Rebounds | 28 of 34 | 101 of 109 | |
| Assists | 14 of 20 | 42 of 44 | |
| Threes | 14 of 17 | 33 of 35 | |

Threshold sensitivity, reported only (the 3 pp threshold was fixed beforehand by CLA-285's bucket):

| Threshold | Vetoed legs | Vetoed hit | Kept legs | Kept hit |
|---:|---:|---:|---:|---:|
| 0 pp | 283 | 88.3% | 26 | 88.5% |
| 1 pp | 239 | 86.6% | 70 | 94.3% |
| 2 pp | 178 | 83.7% | 131 | 94.7% |
| **3 pp** | **113** | **78.8%** | **196** | **93.9%** |
| 5 pp | 53 | 75.5% | 256 | 91.0% |
| 8 pp | 28 | 85.7% | 281 | 88.6% |

**Tracked tight legs at 90c+ (not placed), Dec 21–26, outside the fit window:**

| Class | Vetoed | Kept | z |
|---|---|---|---|
| NO ceilings | 28 of 36, 77.8%, mid 91.6 | 704 of 751, 93.7% | −2.54 |
| Standard YES | 50 of 60, 83.3%, mid 91.0 | 292 of 316, 92.4% | −1.68 |

Across all price levels the effect is small (E4 gap bands): legs with the book at least 5 pp under the ask ran −2.6 pp against the mid (347 legs), and legs at least 5 pp over ran +2.3 (471 legs). **The disagreement matters only in the 90c+ tail.**

**Steam, which is the 88M stale-quote rule.** Move = the close main line inverted the same way, minus the open (look-ahead, an upper bound):

| Move | Legs | Hit | Against the rest |
|---|---|---|---|
| Toward us by 2+ pp | 24 | 91.7% | 88.1% (z 0.61) |
| Away from us by 2+ pp | 29 | 89.7% | 88.2% (z 0.24) |

**Null.** This agrees with CLA-635 and CLA-638: Kalshi absorbs the move.

### 3.4 E3: ticket attribution (`e3_ticket_attribution.py`)

The input is 72 settled Kalshi tickets from Dec 21–25 in `tl.jsonl`. A ticket counts as a win when every graded leg hit; cash-outs are not modelled.

| Group | Tickets | Won | Stake |
|---|---:|---:|---:|
| Carried at least one vetoed *PROT leg | 29 | 0 | $43.97 |
| Carried no vetoed leg | 43 | 4 | |

The 29 tickets with a vetoed leg held 173 vetoed ticket-legs (legs repeat across waves); 46 of those missed. A vetoed leg missed on 22 of the 29 tickets. **On no ticket were the vetoed legs the only misses.** The veto alone would have saved no Dec 21–25 ticket. This matches the post-mortem sub-index: only cuts to *PROT under 96c, NCAAB legs and unprotected YES legs rescue tickets. The veto improves leg accuracy; replacing about 2 vetoed legs per 10-leg ticket with kept legs at the same ask would multiply ticket hit probability by about (0.939/0.788)² ≈ 1.42. That figure is arithmetic, not a measured rescue.

---

## 4. Why the veto might work (hypotheses, not verified)

- **H1, tail shape.** Kalshi *PROT floors at 90–96c sit 1–1.5 SD below the player's median. Kalshi makers seem to price that lower tail thinner than the book's main line implies once a realistic dispersion is applied. The fitted NB is fat-tailed for points (r = 8) and nearly Poisson for assists and threes. The veto fires when the rung is close enough to the median that the fatter tail matters. This fits the standing "*PROT YES needs 96c+" finding: at 96c+ even the fat-tailed book agrees.
- **H2, maker anchoring.** CLA-637 found one-sided books anchored to the ask, and CLA-652 found that ask-only floors overstate hits. The veto may pick out legs whose ask reflects a maker's default ladder rather than information. Placed rows carry no bid, so this run cannot separate H1 from H2.
- **H3, artefact risk.** r and the shifts were chosen by Brier on tracked legs, which are mostly NO ceilings and standard YES. The placed *PROT sample was never used for fitting, and the threshold was fixed beforehand. Still, 24 looks were taken in this brief (section 8.3), and the Dec 26 forward day had already been viewed by CLA-285 with a different book number. It is not a clean holdout.

---

## 5. Integration spec: top-trader rules × live sharp steam × injury news × live game state

### 5.1 Timeline for one pregame Kalshi parlay

| Time (to tip) | Step | Data | Output |
|---|---|---|---|
| T−12 h (book open) | Poll the Odds API event-odds endpoint for each game. Store the two-way main lines with `snap_utc` = poll time | Odds API v4 event odds | `book_main_n`, `book_main_p_over`, `book_main_ts` |
| T−6 h, T−3 h | Re-poll the main lines. Diff against the previous poll; set `book_changed_at` = first poll whose price differs | same | Book path; steam since any given time |
| Candidate build (prewarm) | Attach `pinv` (the as-of book) to every NBA prop rung, with stamp ≤ decision time. Log `book_gap = pinv − ask` | E1 inversion, frozen params | Shadow fields, no pool change |
| T−90 min to submit | Poll every 5 min. Re-poll on any injury or status change within 60 s | Odds API + ESPN/injury feeds | `book_p_now`, `book_p_at_quote`, `last_status_change_utc` |
| **Submit** | Run the gate (5.2) on every leg with `now` = submit time. Recompute the phase from the start time | Kalshi orderbook GET (bid, ask, last update) | Decision per leg; the ticket is linted |
| After the slate | Score the shadow rows against results once the slate is unsealed; append to the ledger | results | Forward scorecard |

### 5.2 Gate order (first match decides; implemented in `cla659_tt_live_gate.py:evaluate`)

| # | Decision | Condition | Source of the threshold |
|---|---|---|---|
| 1 | BLOCK_RULE | Non-core sport; NCAAB on a Kalshi ticket; YES player prop without `*PROT`; player NO on Kalshi; player listed out, doubtful, IR or suspended | Standing orders; CLA-650 (the pool gate misses doubtful) |
| 2 | BLOCK_INPLAY | `start_utc ≤ now`, recomputed at submit | CLA-644, CLA-651 |
| 3 | HOLD_NEWS | A status change for the player or a listed teammate, from any source, after the Kalshi quote's last update, or within the last 20 minutes | CLA-114 lag of 10–20 minutes; CLA-635 (news is a re-quote trigger) |
| 4 | HOLD_REQUOTE | Quote age over 90 min, width over 5c, or bid under 0.30 | CLA-629, CLA-607, CLA-652, CLA-637 |
| 5 | BLOCK_STEAM | Book our-side probability fell 4+ pp since the Kalshi quote update, and the Kalshi mid moved less than 75% of that | CLA-640; the absorption fraction is new and untested (logged) |
| 6 | SHADOW_VETO | *PROT YES or NO leg at 90–96c, `pinv ≤ ask − 0.03` | **VT-659-1** (this report); shadow only |
| 7 | NOT_EVALUATED | Missing `start_utc`, quote update time, bid or injury status | CLA-650: missing evidence must never read as PASS |
| 8 | PASS | Everything evaluated passed | |

A missing fresh book path does not block a leg. It sets `steam_evaluated = false`, so the scorecard can see how blind the steam gate is, as CLA-650 measured.

**No boost path.** Book ≥ ask + 3 pp (Swisstony), the 50–70c band, under-30c, conviction sizing and probe-then-maker are logged in `tt_fields` and affect nothing. Every one of them is null or untestable (section 2, E1, E2).

### 5.3 Impact by leg type

| Leg type | What changes (shadow) | Expected effect on winning the leg |
|---|---|---|
| Protected star floors (`*PROT` YES 90–96c) | VT-659-1 veto; then **switch players**, never move to a tighter rung | Measured: vetoed legs 73.9% against kept 91.8% inside 90–96c. At 96c+ the veto never fires on a miss |
| Right-tail breakouts (YES far above the median) | `pinv` gives a price for any rung, but the mid stays the probability. Right-tail YES must still be `*PROT`, and those asks sit mostly below the 80c pool floor | None claimed; the longshot side is unbiased at the mid (CLA-195) |
| Independent extreme tail-total and spread boosters | Same as-of inversion on the book main total (normal for NBA, NCAAB and NFL; NB for NHL and MLB). Veto when the book is 3+ pp under the ask. **Hypothesis H-659-2, untested here** | Unknown; CLA-195's book-agrees lead on tail totals died with the open line. CLA-643 found the tail-total mid absorbs DK moves |
| Dabble 16-leg slips | Apply VT-659-1 to Dabble candidates (NO ceilings included: the tracked z was −2.5). Swap vetoed legs for kept legs to keep exactly 16 | Per swapped leg, a 15.9 pp higher hit rate in tracked data (77.8% against 93.7%) |
| Combo multiplier efficiency | Replace a vetoed leg with a kept leg at a similar ask, keeping the multiplier. Do not drop legs | About 1.19× ticket hit per replaced leg; arithmetic, not a measured rescue (E3) |
| Pre-bet audit | Write the shadow row into the immutable pre-bet snapshot, including `book_asof_p`, `book_main_ts`, `steam_evaluated` and the decision | Audit trail for the forward test |
| Post-mortem | For each missed leg, record whether it was vetoed, held or blocked at submit, and whether steam was evaluated | Separates "gate would have caught it" from "gate was blind" |

### 5.4 Staleness rules (exact)

- `book_poll_age_min = (now − last successful poll time) / 60`. The steam check needs this to be 15 minutes or less. **Never** use the pool's `sharp_age_min` (a cache mtime, CLA-635) or Odds API `last_update` (a poll stamp, per the source-status note) as the book update time.
- `book_changed_at` = time of the first poll whose devigged price differs from the previous poll by at least 0.5 pp. Steam = `book_p_now − book_p_at_quote`, where `book_p_at_quote` is the last poll at or before `kalshi_quote_updated_utc`.
- `book_main_ts ≤ now` is required for VT-659-1. A book stamp later than the decision time is discarded; this is the CLA-285 look-ahead trap.
- `kalshi_quote_age_min` comes from the orderbook's last-update time at submit, not from the pool build time.
- The in-play phase is recomputed from the Odds API commence time at submit. The Kalshi occurrence time is 3 h late (CLA-649), so it is not used.

### 5.5 Odds API polling budget (estimate; plan status unverified)

These are estimates from the billing rule in `research/FREE_ODDS_SOURCES.md:241`: cost = markets × region groups, and up to ten named books count as one group.

| Lane | Call | Credits per call | Schedule | About per month |
|---|---|---:|---|---:|
| NBA props | Event odds; 4 main and 4 alternate markets, 1 book group | 8 | T−12h, T−6h, T−3h, then every 5 min from T−90 (21 polls) | 10 games/day × 168 = 50,000 |
| NHL props | Same, 2–3 markets | 3–6 | Same | about 20,000 |
| Game lines (all 6 sports) | Sport odds, h2h/spreads/totals, regions us,eu as in `prewarm_pool.py:591` | 6 | Every 5 min from T−3h | about 100,000–300,000 |
| News re-polls | Event odds on a status change | 8 | Within 60 s of any change | under 10,000 |

The total is well under 1M credits a month, so a 5M plan leaves room to poll every minute in the last 30 minutes before submit. I could not check whether such a plan is active.

---

## 6. Current production behaviour (read-only code facts)

| File:line | Fact | Consequence for this spec |
|---|---|---|
| `research/live_snipe/prewarm_pool.py:576-577` | `load_sharp_payloads(... max_age_min=20.0, ..., prop_max_age_min=720.0)` | Prop sharp data up to 12 h old is accepted |
| `prewarm_pool.py:604-615` | Prop cache age = `time.time() − getmtime(path)` | The age is file age, not book update time (agrees with CLA-635) |
| `prewarm_pool.py:740-766` | Prop `sharp_p` needs an **exact rung match** `(sport, player, stat, line)`. Alt rungs without an Under use `one_sided_over_hold_adj`, which removes half the median two-way hold | Rungs not quoted by books get no sharp_p. One-sided alt Overs are biased low by about 3 pp (CLA-285). The E1 inversion would cover every rung from the main line |
| `prewarm_pool.py:1026-1037` | `best_p = 0.5·model_p + 0.5·sharp_p` | The book number enters the ranking without any as-of check |
| `prewarm_pool.py:1041-1050` | `rank_p` = ask for live legs, else 0.5·best_p + 0.5·ask | |
| `prewarm_pool.py:1160-1175` | Phase recomputed from the Odds API commence time **at pool build**; live legs keep their stale model or sharp p, flagged | Not recomputed at submit |
| `prewarm_pool.py:1176-1177` | Injury gate drops only `out`, `injured reserve` and `suspended`; a None status passes | Fails open (CLA-650); `doubtful` passes |
| `prewarm_pool.py:1184`, `:1271` | Probability gate `best_p < --min-best-p` (default 0.70) | Far below the 90c band, so the gate does not bind on these legs |
| `research/live_snipe/fast_parlay_placer.py:342-384` | `standing_rule_problems`: sport, `*PROT`, protected rules text, NO only on team boosters, price band on **ask**, `max_spread` | No phase, steam, news or book check per leg |
| `fast_parlay_placer.py:515-519`, `:923-929` | The pool phase is used only to **count** live games | No per-leg in-play block at submit (agrees with CLA-651 and CLA-652) |

---

## 7. Shadow output schema `cla659.tt_live_leg.v1`

One JSON row per candidate leg per evaluation, from `cla659_tt_live_gate.py:evaluate(leg, now)`.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla659.tt_live_leg.v1` |
| `ticker`, `side`, `sport` | str | Kalshi market ticker, `yes`/`no`, core sport code |
| `evaluated_at` | float | Epoch seconds at submit (the gate's `now`) |
| `decision` | str | `BLOCK_RULE`, `BLOCK_INPLAY`, `HOLD_NEWS`, `HOLD_REQUOTE`, `BLOCK_STEAM`, `SHADOW_VETO`, `NOT_EVALUATED` or `PASS` |
| `checks.rules` | list[str] | Standing-rule violations |
| `checks.in_play` | bool | `start_utc ≤ now` |
| `checks.news_after_quote`, `checks.news_recent` | bool | Status change after the Kalshi quote update, or within 20 min |
| `checks.player_out` | bool | Status out, IR, suspended or doubtful |
| `checks.width`, `checks.quote_age_min`, `checks.requote` | num, num, bool | Ask − bid; minutes since the Kalshi update; re-quote flag |
| `checks.book_move`, `checks.kalshi_move`, `checks.steam_against` | num, num, bool or null | Our-side book move since the quote update; Kalshi mid move; block flag (null if not evaluated) |
| `checks.book_asof_p`, `checks.book_gap` | num or null | `pinv`, and `pinv − ask` |
| `checks.veto_eligible`, `checks.veto` | bool | Inside 90–96c and *PROT YES or NO; veto fired |
| `missing` | list[str] | Inputs absent (`start_utc`, `kalshi_quote_updated_utc`, `bid`, `injury_status`, `fresh_book_path`) |
| `steam_evaluated` | bool | False when no fresh book path existed |
| `tt_fields` | obj | `entry_band_50_70`, `under_30c`, `swisstony_buy`, `leg_p_of_record` (the mid, or the ask if there is no bid). Logged only |

Input contract per leg:
- Identity and rule fields: `ticker`, `side`, `sport`, `venue` (`kalshi` or `dabble`), `is_player_prop`, `is_prot`, `fam`, `rung_n`.
- Quote fields: `ask`, `bid`, `kalshi_quote_updated_utc`, `kalshi_mid_at_quote`.
- Timing and status fields: `start_utc`, `injury_status`, `last_status_change_utc`.
- As-of book fields: `book_main_n`, `book_main_p_over`, `book_main_ts`.
- Steam fields: `book_p_now`, `book_p_at_quote`, `book_poll_age_min`.

Ticket lint (`lint_ticket`) flags Protected Picks off, a YES prop without `*PROT`, NCAAB legs, and more than 2 NHL legs per team (CLA-642). Dabble lint (`lint_dabble`) flags any slip that is not exactly 16 legs, and any non-core sport.

### Pseudocode (gate core)

```
for leg in candidates:                       # at SUBMIT, not at pool build
    now = clock()
    if rule_violations(leg):                 -> BLOCK_RULE
    if leg.start_utc <= now:                 -> BLOCK_INPLAY
    if status_changed_after(leg.kalshi_quote_updated) or status_changed_within(20 min):
                                             -> HOLD_NEWS (re-fetch the Kalshi book, re-run)
    if quote_age > 90 min or width > 5c or bid < 0.30:
                                             -> HOLD_REQUOTE
    if fresh_book_path(leg, max_age=15 min):
        move = book_p_now - book_p_at_quote
        if move <= -0.04 and kalshi_mid_move > 0.75*move:   # not absorbed
                                             -> BLOCK_STEAM
    pinv = nb_invert(open_main_line, rung, r[fam]) then logit shift   # stamp <= now
    if 0.90 <= ask < 0.96 and (prot_yes or no_leg) and pinv <= ask - 0.03:
                                             -> SHADOW_VETO (log only; live: switch player)
    if any required input missing:           -> NOT_EVALUATED
    else                                     -> PASS
```

---

## 8. Promotion criteria and multiple testing

### 8.1 VT-659-1 (pre-registered here, parameters frozen)

- **Rule.** NBA player-prop leg, *PROT YES or NO, ask in [0.90, 0.96), and `pinv ≤ ask − 0.03`.
  - `pinv` is the NB inversion of the opening two-way main line, with r = {points 8, rebounds 48, assists 512, threes 512} and logit shifts {YES −0.2484, NO +0.2724}.
  - The book stamp must be at or before the decision time.
- **Forward window.** The shadow rows may be written for any slate. Scoring results from Dec 27 onward needs Blaine's explicit unsealing. Backtest 05 stays first.
- **Promote to a live veto only if all of these hold:**
  1. At least 120 vetoed legs across at least 25 games and at least 5 slates.
  2. Vetoed hit minus kept hit ≤ −6 pp, with game-clustered **t ≤ −3.0**.
  3. Vetoed hit minus ask ≤ −5 pp.
  4. The sign is the same on at least 70% of slates that have 5 or more vetoed legs.
  5. Kept legs are calibrated within ±2 pp of the ask.
  6. A ticket-level replay shows that switching players (same ask band, never a tighter rung) does not lower the ticket hit rate.
  7. Blaine has reviewed the result and said yes.
- **Kill early** if, after 60 vetoed legs, the difference is above −2 pp.
- **Never** use the rule as a boost. The "book agrees" side is null (E1).

### 8.2 Other items

| ID | Item | Status |
|---|---|---|
| H-659-2 | Tail-total and spread veto from the as-of book main total | Untested; needs an as-of game-line path (the CLA-594 NFL path file; the NCAAB DK open in `CLA-194_scripts/ncaab_bk.jsonl`) |
| H-659-3 | Steam absorption fraction 0.75 in BLOCK_STEAM | Untested threshold; logged only, as the CLA-640 block is defined on raw cents |
| H-659-4 | VT-659-1 on NHL props (SOG and points) | Data on disk (`CLA-284_scripts/book_props_nhl.jsonl`); not run |

### 8.3 Multiple-testing ledger entry (proposed; not appended to any shared ledger by this worker)

There were 24 looks in this brief:
- dispersion grid selection: 1, chosen on training data only;
- blend: 1;
- book-agrees split: 1;
- veto split, pre-defined bucket: 1;
- threshold sensitivity: 6;
- price bands: 3;
- distance bands: 4;
- tracked std YES and NO ceilings: 2;
- close-main veto: 1;
- move toward and away: 2;
- no-later-move check: 1;
- ticket attribution: 1.

The pooled veto has two-sided p ≈ 0.0009. Holm across 24 looks gives 0.022, so it survives family-wise at 0.05 in sample. The Dec 26 forward day alone (27 of 32 against 50 of 53) does not reach t 3. The entry is saved as `CLA-659_scripts/ledger_entry_cla659.json`.

---

## 9. Limits

- NBA props only, over 5 graded dates (Dec 21–26) of placed legs; 30 games carry vetoed legs.
- Placed legs carry no bid, so the veto is measured against the ask, not the mid, for *PROT legs. Tracked legs (with a mid) show the same sign.
- The open snapshot is a single poll about 12 h before tip. A production poll at T−3 h may carry more information and may also be absorbed more fully by Kalshi. That has to be measured forward.
- The inversion assumes one NB shape per family for every player. Points r = 8 drives most points vetoes; a player-specific dispersion might change which legs fire.
- E3 ticket outcomes ignore cash-outs, and the 0 of 29 against 4 of 43 contrast is weak (about p 0.1).
- `python3` ran in this session. The prototype selftest passed, and the pure-Python NB matched the scipy version to 6 decimals on four checks. The prototype has not been run on a live pool.

---

## 10. Files (`research/claude_architect/reports/CLA-659_scripts/`)

| File | Ran? | Content |
|---|---|---|
| `asof_book_inversion.py` | Yes | E1: open-line index, NB inversion, dispersion and shift fit (Dec 15–20), walk-forward Brier, *PROT split. Writes `e1_legs_asof.jsonl`, `e1_results.json` |
| `e2_veto_checks.py` | Yes | E2: veto by date, family, band and distance; tracked legs; close-main veto; move checks. Writes `e2_results.json`, `e2_prot_legs.jsonl` |
| `e3_ticket_attribution.py` | Yes | E3: ticket-level attribution, Dec 21–25. Writes `e3_results.json` |
| `e4_calibration.py` | Yes | E4: reliability and gap bands. Writes `e4_results.json` |
| `cla659_tt_live_gate.py` | Selftest passed | Shadow gate `evaluate()`, `lint_ticket()`, `lint_dabble()`, pure-Python NB; `--selftest`, or `<legs.jsonl> <now_epoch>` |
| `ledger_entry_cla659.json` | n/a | Proposed multiple-testing entry |
| `README.md` | n/a | How to rerun, check values |
