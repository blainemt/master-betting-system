# CLA-464 — Failure-Mode and Post-Mortem Review: Source status this run

Run: 2026-12-27, 22:55–23:15 PT. Research only. Slates 2026-12-01 to 2026-12-26; no Dec 27+ result was opened.

## Executive summary

1. **The brief topic is a discovery-file heading.** "Source status this run" (`research/discovery/2026-12-24_discovery.md:27-31`) records the scout's web fetches: a Reddit HTML placeholder, 0 Hacker News hits, and an arXiv timeout plus a throttled call. None of that touches a ticket. I reviewed the closest betting reading instead: the data-source status of each leg at the moment we bought it (game phase, tracker coverage, quote and model freshness, recent price change, availability label, pre-bet audit verdict).
2. **Status at placement explains almost none of our losing tickets.** On 294 placed Kalshi tickets ($671.02, 6 won, 11,130 ticket-legs), dropping legs flagged by any single status family rescues 0–2 tickets beyond what their asks imply. The comparison rule, dropping sub-96c `*PROT` YES floors, rescues 21 tickets where 9.2 were expected.
3. **After-start legs:** 699 unique legs were bought after the scheduled start. They hit 2.2 pp under the ask (game-clustered SE 1.3), or −1.6 (SE 1.6) once sub-96c `*PROT` floors are removed. The pre-game control is −0.2 (SE 0.7). Every ticket holding an after-start leg also lost on some other leg, so the observed ticket cost is 0 tickets (1.5 expected at the ask). Blocking them is a hygiene rule, not a hit-rate fix.
4. **The one leg-level signal is "settling" legs:** legs whose tracker price dropped, or first listed, within 35 minutes before purchase. They hit 4.6 pp under the ask (SE 1.7, n 625, 176 games), negative in all three date folds and unchanged after removing sub-96c `*PROT` floors. Legs whose price rose in the same window are null (−0.5, SE 1.8), which supports a news-still-arriving reading. Almost all of the gap sits below 85c (−10.9, SE 4.3). At 85c+ it is −2.6 (SE 2.1), and walk-forward Brier there is unchanged (+0.00001). Also removing NCAAB, as the sibling brief CLA-461 did, leaves z −2.0 (Bonferroni bar ≈ 2.9). At 85c+ the price-rise mirror is just as negative (−2.9 vs −2.1). It counts as a sub-85c shadow lead only.
5. **Staleness flags are null again.** Over-90-minute quote age, 6-hour-old model output and stale looks are null or positive against the ask. This confirms CLA-182/209/272.
6. **The pre-bet audit cannot gate anything as built.** All 26 Dec 26 receipts say BLOCK because `calibrated_model_p` and `unscreened_price_proxy` fail on every leg (`research/preflight/prebet_audit.py:1130,1134`). Leg hit rates are identical across those checks (−0.3 pp on every row). Making BLOCK binding, as CLA-370 recommended, would block 100% of tickets. **Fix:** split the audit into hard blocks (started or closed market, OUT/Doubtful player, NCAAB on Kalshi, non-`*PROT` YES prop, Dabble ≠ 16 legs) and advisory checks (missing calibration, price proxy, sharp unverified, staleness), and bind only the hard blocks.
7. **Blind spots:** 43.6% of ticket-legs have no status row at all (NFL/NCAAF never tracked, NCAAB tracking ended Dec 23, no tracker quote). The status table also silently drops every void leg: 0 of 126 void ticket-legs appear in it. Both are post-mortem defects, and specs for fixing them are below.
8. **No promotion.** All proposals are shadow-only pending Blaine's yes, with forward t ≥ 3.0 required.

---

## 1. What the topic is, and the literal content

`research/claude_architect/auto_replenish.py` turns discovery-file headings into briefs. This is the heading trap noted in CLA-182, so this brief is the post-mortem lens on a heading that describes web-fetch health:

| Source (Dec 24 scout) | Status | Ticket relevance |
|---|---|---|
| Reddit r/Kalshi top.json | HTML placeholder, not JSON; earlier fetches blocked | none |
| HN Algolia (2 queries) | 0 hits | none |
| arXiv export API | 1 timeout, 1 throttled response; used the abs page for 2607.14430 | none (parlay-markup paper; already in the gap ledger) |
| Pages used | 4 of 6 fetches returned data, 2 failed | none |

**Failure mode FM-0 (process):** headings such as "Source status this run", "Not found" and "Verdict" keep becoming six-lens briefs. Counting follow-throughs, this is at least the ninth source-status brief (CLA-182, 185, 209, 272, 275, 370, 373, 398, now 464). **Fix:** `auto_replenish.py` should skip headings matching `^(Source status|Not found|Not done|Verdict)` or mark them `kind: meta`. That is a production-file change, so it needs Blaine's yes; I did not edit it.

## 2. Data and method

**Inputs.** All are earlier research extracts or append-only JSONL; no database was opened.

| File | Rows | Use |
|---|---|---|
| `reports/CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl` | 11,130 ticket-legs, 294 tickets, 5,905 unique legs | status at placement (`cla300.source_status.v4`), leg hit (`result` 1/0, already side-adjusted), ask paid |
| `reports/CLA-300_scripts/shadow_tickets_placed_v2.jsonl` | 294 | stake, declared leg count |
| `reports/CLA-300_scripts/combo_grades.jsonl` | 737 graded rows → 562 tickets | hit/miss/void per leg, ticket result |
| `data/real_kalshi_combos.jsonl` (settlement rows, `slate_date` < 2026-12-27) | 591 | max payout per ticket (195 of 294 joined) |
| `research/preflight/receipts/2026-12-26/*.json` | 26 receipts, 819 receipt-legs | audit verdicts and per-leg checks |

**Checks.** v4 ticket result agrees with the combo grade on 293 of 294 tickets (5 won in both, 288 lost in both). One ticket hits on every v4 leg but is graded lost, which means a leg row is missing. 237 of 294 tickets have all declared legs.

**Status families.** Flags come from CLA-272 stage B (`reports/CLA-272_scripts/stage_b_status.jq`, line 5), computed at the placement time:

| Family | Exact definition at placement |
|---|---|
| AFTER_START_LIVE | `min_to_tip < −15` and no live probability (`PHASE_LIVE_NO_LIVE_P`) |
| TIPPING_0_15 | `−15 ≤ min_to_tip < 0` |
| AFTER_START_ANY | either of the above |
| UNVERIFIABLE_FEED | `SPORT_NOT_TRACKED` (no tracker look within 24 h) or `NO_TRACKER_QUOTE` or `PHASE_UNKNOWN` (no tip time) |
| LOOK_STALE_90M | tracked sport, last tracker look more than 90 min before placement |
| QUOTE_UNCHANGED_90M | quote last changed more than 90 min before placement, looked at within 90 min |
| MODEL_STALE_6H | model snapshot 6 h or more old |
| QUOTE_SETTLING | quote changed ≤ 35 min before placement **and** the change was a mid drop (`px_dn`) or a first listing |
| QUOTE_WIDE_5C | tracker ask − bid ≥ 0.045 |
| AVAIL_LISTED | ESPN tier OUT/DOUBTFUL/QUESTIONABLE/DTD_OTHER (snapshot ≤ 180 min) or tracker injury label listed |
| CTX_PROT_FLOOR_LT96 | comparison only: `*PROT` YES floor with ask < 0.96 (the known largest failure, CLA-394/452) |

**Units.**
- Leg tests use unique legs (leg, slate), counted filter-then-unique with the earliest flagged placement. I report hit − ask with standard errors clustered by game (ticker event segment).
- Ticket tests use all 294 tickets. Each family gets four tests:
  - **Rescue.** A lost ticket counts as rescued when every miss is a flagged leg. The null expectation is `E_null = Σ_t Π_{keep} a × (1 − Π_{drop} a)`, i.e. leg hits at their asks, as in CLA-456.
  - **Placebo.** Drop the same number of ask-matched unflagged legs (500 draws). This is only informative when few legs are flagged, because it cannot drop more legs than remain unflagged.
  - **Conditional kill.** Among tickets whose unflagged legs all hit, compare tickets killed by flagged legs with `Σ (1 − Π_{drop} a)`.
  - **Swap.** Replace flagged legs with unflagged legs at the same ask band. Gain = `Σ_{rescuable} Π h(a)`; loss = `Σ_{won with flag} (1 − Π h(a))`.
- **Walk-forward.** Per-slate offset learned on earlier slates only (shrinkage k = 50), scored by Brier against the raw ask.
- **Folds.** F1 Dec 1–12, F2 Dec 13–20, F3 Dec 21–26.

## 3. Results

### 3.1 Leg level: hit − ask by status family (unique legs)

| Family | n | games | hit % | ask % | hit − ask, pp (SE) | never-flagged legs: n, gap (SE) | hit − tracker mid (SE) |
|---|---|---|---|---|---|---|---|
| AFTER_START_LIVE | 386 | 69 | 86.5 | 89.1 | −2.6 (1.8) | 4,848, −0.8 (0.6) | +1.2 (2.2) |
| TIPPING_0_15 | 182 | 13 | 84.6 | 89.2 | −4.6 (1.5) | 5,051, −0.8 (0.6) | −0.8 (2.7) |
| AFTER_START_ANY | 699 | 91 | 85.8 | 88.1 | −2.2 (1.3) | 4,535, −0.7 (0.7) | +0.2 (1.5) |
| UNVERIFIABLE_FEED | 2,216 | 217 | 85.1 | 85.9 | −0.8 (1.0) | 3,017, −1.0 (0.7) | n/a |
| LOOK_STALE_90M | 191 | 14 | 84.8 | 86.0 | −1.2 (3.0) | 5,051, −0.9 (0.6) | n/a (9) |
| QUOTE_UNCHANGED_90M | 1,343 | 246 | 87.5 | 87.5 | +0.0 (1.0) | 3,890, −1.2 (0.7) | +1.3 (1.0) |
| MODEL_STALE_6H | 1,082 | 147 | 87.4 | 86.4 | +1.1 (1.1) | 4,151, −1.4 (0.7) | +2.0 (1.1) |
| **QUOTE_SETTLING** | **625** | **176** | **83.2** | **87.8** | **−4.6 (1.7)** | 4,608, −0.4 (0.6) | −3.2 (1.7) |
| QUOTE_WIDE_5C | 82 | 44 | 82.9 | 89.2 | −6.3 (4.6) | 5,151, −0.8 (0.6) | −3.1 (4.7) |
| AVAIL_LISTED | 5 | 4 | 60.0 | 88.2 | (n too small) | | |
| CTX_PROT_FLOOR_LT96 | 681 | 43 | 81.1 | 87.5 | −6.4 (2.0) | 4,552, −0.1 (0.6) | −3.5 (2.5) |

**By fold** (pp, SE):

| Family | F1 Dec 1–12 | F2 Dec 13–20 | F3 Dec 21–26 |
|---|---|---|---|
| AFTER_START_ANY | −0.2 (4.4), n 70 | −0.6 (2.9), n 161 | −3.1 (1.5), n 468 |
| TIPPING_0_15 | −19.8 (9.1), n 12 | +1.1 (1.2), n 39 | −4.9 (1.0), n 131 |
| QUOTE_SETTLING | −6.8 (3.0), n 178 | −2.7 (4.3), n 134 | −4.1 (2.4), n 313 |
| QUOTE_UNCHANGED_90M | +1.5 (1.4) | +1.7 (2.4) | −2.3 (1.5) |
| MODEL_STALE_6H | +0.5 (1.7) | +3.0 (2.0) | +0.5 (2.3) |
| UNVERIFIABLE_FEED | +0.8 (1.7) | −0.2 (2.3) | −1.8 (1.3) |

**Share of misses equals share of legs** for every family except settling: 9.3% of ticket-leg misses against 7.7% of ticket-legs. After-start legs are 10.3% of both, unverifiable 44.2% vs 43.6%, and sub-96c `*PROT` 20.6% vs 17.4%.

### 3.2 Confound check: remove sub-96c `*PROT` floors

The Dec 21–26 after-start and tipping gaps overlap the sub-96c `*PROT` failure, which was concentrated in the same slates.

| Family, sub-96c `*PROT` removed | n | hit − ask (SE) | by sport | by class |
|---|---|---|---|---|
| AFTER_START_ANY | 596 | −1.6 (1.6) | NBA −1.4 (1.9) n 425; NHL −6.9 (4.2) n 95; NCAAB +3.6 (3.0) n 76 | ceil −3.0 (2.5); spread −6.1 (5.0); floor −0.4 (2.1); total +2.7 (3.2) |
| AFTER_START_LIVE | 334 | −2.7 (2.1) | NBA −4.2 (2.9) | ceil −8.5 (4.1) n 81 |
| TIPPING_0_15 | 131 | −2.5 (2.5) | NBA −1.1 (1.8) | |
| QUOTE_SETTLING | 483 | −4.6 (1.9) | NBA −3.8 (2.5) n 295; NHL −7.1 (4.6) n 83; NCAAB −5.2 (3.9) n 105 | ceil −3.5 (2.5) n 292; floor −8.0 (5.1) n 86; total −10.7 (6.0) n 56; spread +0.5 (5.2) |
| Pre-game control | 3,424 | −0.2 (0.7) | | |

After-start legs by minutes past the scheduled start (ex sub-96c `*PROT`): 0–15 min −2.5 (2.5, n 131); 15–60 min −2.9 (2.4, n 262); 60–120 min −1.1 (3.2, n 178); 120+ min +12.1 (n 25, games nearly decided). Live NBA player NO ceilings (−8.5, SE 4.1) are the weakest after-start cell. They are bought at a pre-game ask while the game state has already moved.

**Settling detail** (ex sub-96c `*PROT`):

| Cut | n | hit − ask (SE) |
|---|---|---|
| ask < 0.85 | 118 | −10.9 (4.3); folds −12.4 (5.9), −2.9 (6.6), −17.8 (10.6) |
| ask 0.85–0.90 | 156 | −3.2 (3.5) |
| ask 0.90–0.95 | 197 | −1.5 (2.4) |
| ask ≥ 0.85 pooled | 365 | −2.6 (2.1); folds −3.4 (3.2), −2.6 (5.0), −2.0 (2.8) |
| last change = price drop | 389 | −4.6 (2.2) |
| last change = first listing | 94 | −4.9 (4.1) |
| change 0–10 / 10–20 / 20–35 min before purchase | 261 / 77 / 145 | −3.1 (2.5) / −1.3 (3.9) / −9.3 (3.9) |
| **Mirror:** price rose ≤ 35 min before purchase | 433 | **−0.5 (1.8)** |
| Mirror: flat or model-only change ≤ 35 min | 80 | −3.2 (4.2) |

**Reading (hypothesis, not verified).** A falling mid just before purchase marks information that is still arriving. CLA-114 measured Kalshi lagging ESPN injury news by 10–20 minutes, and the legs keep underperforming even the new mid (−3.2 vs mid). Legs whose price rose in the same window, and so had information arrive in our favor, are fine. The effect lives below 85c, where we rarely build Protected tickets anymore.

### 3.3 Ticket level: two-sided counterfactual of dropping flagged legs

Legend: tix = tickets holding a flagged leg; 1-miss = of the 16 tickets that lost on exactly one leg, how many lost on a flagged leg; obs / E_null = tickets rescued, observed vs expected at the ask; won = won tickets holding a flagged leg (the passed-winner side).

| Family | tix | flagged ticket-legs hit / miss | 1-miss | rescued obs / E_null | placebo mean (p95) | won | swap: E gain / E loss |
|---|---|---|---|---|---|---|---|
| AFTER_START_ANY | 31 | 414 / 59 | 0 | **0 / 1.47** | 0.01 (0) | 0 | 0 / 0 |
| TIPPING_0_15 | 10 | 118 / 22 | 0 | 0 / 0.27 | 0 | 0 | 0 / 0 |
| UNVERIFIABLE_FEED | 135 | 2,242 / 325 | 6 | 8 / 17.05 | 4.0 (4) | 1 | +1.39 / −0.67 |
| LOOK_STALE_90M | 26 | 593 / 95 | 1 | 2 / 4.96 | 1.0 (1) | 0 | +0.17 / 0 |
| QUOTE_UNCHANGED_90M | 190 | 1,913 / 315 | 7 | 13 / 10.96 | 3.5 (5) | 0 | +2.49 / 0 |
| MODEL_STALE_6H | 162 | 1,421 / 234 | 6 | 15 / 11.53 | 2.2 (4) | 0 | +3.61 / 0 |
| **QUOTE_SETTLING** | 106 | 628 / 138 | 2 | **2 / 2.17** | 0.50 (2) | 0 | +1.59 / 0 |
| QUOTE_WIDE_5C | 70 | 105 / 27 | 1 | 1 / 0.31 | 0 | 0 | +0.80 / 0 |
| AVAIL_LISTED | 4 | 3 / 1 | 0 | 0 / 0.00 | 0 | 0 | 0 |
| STATUS_NOT_GREEN | 121 | 2,113 / 293 | 6 | 8 / 13.45 | 4.0 (4) | 0 | +1.35 / 0 |
| *CTX_PROT_FLOOR_LT96* | 75 | 1,222 / 273 | 5 | ***21 / 9.22*** | 0.00 | 0 | +4.05 / 0 |

How to read it:
- Rescue below E_null (after-start, unverifiable, look-stale, not-green) means the tickets holding those legs died on other legs more often than chance. A status veto would not have saved them.
- The staleness families rescue a little above E_null (13 vs 11.0, 15 vs 11.5). These are large-D cases: 8 to 64 legs dropped per ticket, which shortens tickets mechanically. Their leg-level gaps are ≥ 0. Shortening, not staleness, does the rescuing (see CLA-456 on mechanical rescue).
- Settling legs rescue exactly what chance predicts (2 vs 2.17).
- The comparison rule rescues 2.3× chance: 21 tickets, $50.80 staked. The 18 with a payout on disk would have paid about $126.11 at the shortened multiple (max payout × Π dropped asks).

**Conditional kill test, clustered by reused legs.** Tickets whose unflagged legs all hit, killed by flagged legs:

| Family | tickets | killed obs / exp | distinct miss-sets | distinct miss legs |
|---|---|---|---|---|
| QUOTE_SETTLING | 2 | 2 / 0.34 | 2 | 2 (both NCAAB lines: Dec 3 SDAK–UNF total, Dec 9 UNH–MARQ spread) |
| MODEL_STALE_6H | 15 | 15 / 11.17 | 8 | 19; one Dec 3 NHL pair (Bourque, Dunn points NO) is on 5 tickets |
| QUOTE_UNCHANGED_90M | 13 | 13 / 10.17 | 7 | 10; same Dec 3 pair on 4, Giannis 8+ reb `*PROT` on 4 |
| UNVERIFIABLE_FEED | 8 | 8 / 7.03 | 8 | 10 |
| CTX_PROT_FLOOR_LT96 | 21 | 21 / 17.09 | 16 | 38 |

The naive z-scores (MODEL_STALE 3.0, settling 3.1) are invalid because reused legs make tickets correlated. Settling's two kills are NCAAB lines, and NCAAB is now excluded from live Kalshi tickets.

### 3.4 Voids (availability source)

- 126 void ticket-legs on 82 graded combos through Dec 26 (`combo_grades.jsonl`): NBA 76, NHL 39, NFL 11; 36 are `*PROT` protected exits. 81 of 82 void tickets also had a miss. Total multiplier wasted, Σ ln(1/a), is 10.10.
- **Trap (FM-6):** 0 of the 126 void ticket-legs appear in the v4 placed-leg status table. The upstream builder dropped them (also seen in `CLA-185_scripts/placed.jsonl`). Any status post-mortem on that table under-counts availability failures to zero.
- From CLA-300 (`void_postmortem_tickets.json`): 15 tickets carried a did-not-play void, none won, and all 15 had other misses. The ESPN tier at tip − 60 caught 7 of the 15 ticket voids (Hachimura OUT on 5 tickets Dec 25; Kuminga OUT). The 9 voids on NOT_LISTED players are unforecastable at decision time.
- On the evidence available (CLA-398: one void-without-miss combo paid 89.8%, scalar settlement), a void is EV-neutral. What it costs is multiplier, not the ticket. The CLA-370 must-swap and should-swap rules (Out/Doubtful, fresh Questionable → switch player) remain the right fix. They cost little: CLA-300 found replacements for 335 of 336 flagged legs at −0.3 pp ask.

### 3.5 Pre-bet audit receipts (Dec 26, the only pre-seal slate with receipts)

- 26 receipts, 26 BLOCK. Block checks by receipt-leg: `unscreened_price_proxy` 819 of 819, `calibrated_model_p` 819 of 819, `zero_closed_settled_started` 633, cross-ticket contradictions 280, duplicate NO legs 19.
- Per-leg checks joined to results (405 receipt-legs): `calibrated` BLOCK, `price_proxy` BLOCK, `open_market` BLOCK, and `sharp` UNVERIFIED are each on 100% of legs, so each splits nothing (−0.3 pp everywhere). The `nhl_goalies` FLAG legs hit +7.8 pp over the ask (127). `prot_yes_player_prop` PASS legs come in at −2.5 (267).
- Started-game blocks (48 unique legs): 37 the tracker also calls live hit +2.0 pp. 11 the tracker calls pre-game hit −5.8 pp. The audit and the tracker therefore disagree on start time for 11 legs. Not reconciled; possibly the pool `start_utc` offset trap from CLA-303.
- `prebet_audit.py:1406` states "audit only: never blocks or delays placement". The always-BLOCK problem comes from lines 1130 and 1134, which fire whenever any leg lacks a calibrated p or is a price proxy. That is true of every placer leg. CLA-373 saw the same on 32 of 32 Dec 27 receipts.

### 3.6 Coverage blind spot

4,857 of 11,130 ticket-legs (43.6%) are UNVERIFIABLE_FEED:
- NFL and NCAAF have never been in the forward tracker.
- NCAAB tracking stopped Dec 23.
- Some NBA/NHL legs were never quoted by the tracker.

Their gap matches the never-flagged control (−0.8 vs −1.0), so this is a measurement gap, not a measured loss. Still, for 44% of what we buy we cannot say whether the game had started or the quote was fresh.

### 3.7 Calibration and Brier (walk-forward)

| Family (unique legs) | n scored | Brier raw ask | Brier with WF offset | Δ |
|---|---|---|---|---|
| AFTER_START_ANY | 548 | 0.12090 | 0.12120 | +0.00030 (worse) |
| LOOK_STALE_90M | 188 | 0.12006 | 0.12007 | +0.00002 |
| UNVERIFIABLE_FEED | 2,216 | 0.11902 | 0.11910 | +0.00008 |
| QUOTE_SETTLING (all asks) | 438 | 0.13191 | 0.13136 | **−0.00054** |
| QUOTE_UNCHANGED_90M | 1,111 | 0.10241 | 0.10261 | +0.00021 |
| MODEL_STALE_6H | 1,052 | 0.10226 | 0.10235 | +0.00008 |
| Settling vs not, two cells, 85c+ ex sub-96c `*PROT` | 3,268 | 0.08340 | 0.08341 | +0.00001 |

Only settling improves Brier out of sample, and only when sub-85c legs are included.

### 3.8 Reconciliation with CLA-461 (sibling brief, same night)

CLA-461 ("Source status", worker 5, 22:53–23:25 PT; `reports/cla-461_failure_mode_and_post_mortem_review_source_status.md`) ran the same post-mortem in jq, on a void-inclusive join (`CLA-461_scripts/tl3.jsonl`).

**Agreement:**
- no source-status rule reaches |z| 3;
- voids never decided a ticket;
- after-start legs are weakly negative and unstable;
- the audit is always BLOCK and carries no information.

Our after-start numbers match within error: −2.6 (SE 1.6, n 510) there vs −2.6 (SE 1.8, n 386) here for the no-live-price cell.

**What this brief adds:**
1. **Direction split of the "changed ≤ 35 min" cell.** CLA-461 pooled both directions (`CHG_LT35`). Net of sub-96c `*PROT` and NCAAB:

   | last change ≤ 35 min before purchase | n (games) | hit − ask (SE) | F1 / F2 / F3 | at 85c+ |
   |---|---|---|---|---|
   | mid drop or first listing | 378 (100) | −4.5 (2.2), z −2.0 | −5.9 / −3.3 / −4.5 | −2.1 (2.4), n 297 |
   | mid rise | 332 (87) | −1.4 (2.1) | −0.9 / −2.5 / +0.3 | −2.9 (2.5), n 234 |
   | flat or model-only | 68 (30) | −4.6 (4.9) | | |
   | any change (CLA-461's cell) | 734 (115) | −2.6 (1.5) | | −2.3 (1.6) |

   The drop/first-listing cell is negative in every fold, but it fails the multiple-testing bar. At 85c+, where our tickets live, direction carries no information. So FIX-2 stays a sub-85c shadow flag only.
2. Ticket rescue against `E_null` and the conditional kill test with reused-leg clustering (§3.3).
3. The 11 legs where the audit and the tracker disagree on start time (§3.5).

**Where we differ:**
- CLA-461 keeps the width ≥ 5c veto (walk-forward Brier gain on 53 test legs). Here wide legs are −6.3 (SE 4.6, n 82) and −6.2 ex-PROT (n 65). Same sign, too few for a z above 1.4. I have no objection to keeping that existing CLA-125 rule as a seatbelt.
- CLA-461's FX-4 (missing asks, Dabble `ungraded_nobox`) and this brief's FIX-4/FIX-5 (placement-time quote capture, void-preserving join) are complementary. `tl3.jsonl` already is the research-side fix for FIX-5; the placer-side logging is still missing.

## 4. Failure modes, ranked by impact on winning a parlay leg

| ID | Failure mode | Evidence | Ticket impact Dec 1–26 | Fix |
|---|---|---|---|---|
| FM-1 | Audit verdict carries no information (always BLOCK) | 26/26 Dec 26 and 32/32 Dec 27 receipts BLOCK; per-leg checks constant | Hard blocks (started legs, D26LATE) were placed through | FIX-1 severity split |
| FM-2 | Settling legs: bought ≤ 35 min after a mid drop or first listing | −4.6 pp (SE 1.7), 3/3 folds, mirror null; −10.9 below 85c | 2 tickets vs 2.17 expected; ≈ $2.93 | FIX-2 shadow flag + FIX-3 re-check |
| FM-3 | After-start legs at pre-game asks | −2.2 (1.3); ex-PROT −1.6 (1.6); live NBA ceilings −8.5 (4.1) | 0 tickets vs 1.47; 1,034 ticket-legs spent ×1.138 multiplier each | FIX-1 hard block (already a standing rule) |
| FM-4 | Status unknowable for 44% of legs | 4,857 ticket-legs; NFL/NCAAF never tracked | unknown; gap equals control | FIX-4 placement-time quote capture |
| FM-5 | Availability voids | 126 void ticket-legs; ESPN tier catches 7/15 DNP-void tickets | 0 tickets lost to a void alone; multiplier waste | CLA-370 SS-1/SS-2 swaps (unchanged) |
| FM-6 | Post-mortem status table drops void legs | 0/126 voids in v4 | under-counts FM-5 | FIX-5 |
| FM-7 | Staleness flags treated as risk | null or positive in every fold | none; vetoing them would discard winners | keep as telemetry only |
| FM-0 | Meta headings become briefs | ≥ 9 briefs on this heading | research budget | skip-list in `auto_replenish.py` (needs yes) |

For scale: the non-source-status sub-96c `*PROT` floor failure costs more tickets than all source-status failures combined (21 rescues vs 9.2 expected). The source-status topic is not where hit rate is being lost.

## 5. Fixes: implementable specs (shadow only)

### FIX-1 Audit severity split (highest value; fixes FM-1 and FM-3)

Hard blocks, binding once Blaine approves. Each is an existing standing rule or a measured void or miss source:

```
HARD = {
  "zero_closed_settled_started",        # leg market closed/settled, or start_utc <= audit time (5 min grace)
  "zero_ncaab_on_kalshi",
  "prot_mandatory_yes_player_prop",     # every Kalshi YES player prop must be *PROT
  "dabble_exactly_16_legs",
  "avail_must_swap",                    # ESPN tier OUT/DOUBTFUL, snapshot <= 180 min old (CLA-370 SS-1)
}
ADVISORY = {"calibrated_model_p", "unscreened_price_proxy", "sharp_unverified",
            "quote_unchanged_90m", "model_stale_6h", "look_stale_90m", "quote_settling"}

def verdict(checks):
    if any(c.status == "BLOCK" and c.check in HARD for c in checks): return "BLOCK"
    if any(c.status in ("BLOCK", "FLAG") for c in checks):          return "ADVISE"
    return "PASS"
```

- **Start-time source.** Use the minimum of the Kalshi market `occurrence_utc`, the ESPN scoreboard start, and the pool `start_utc` corrected for the +3 h offset. Log all three. On disagreement greater than 10 min, emit `START_TIME_CONFLICT` as ADVISE. That covers the 11 legs the audit and tracker disagreed on.
- **Expected effect, Dec 1–26 replay.** 1,034 after-start ticket-legs removed; 0 tickets lost or gained (§3.3). Receipts change from 100% BLOCK to BLOCK only on tickets with a hard failure, so the verdict becomes usable.

### FIX-2 `QUOTE_SETTLING` shadow flag (FM-2)

```
def quote_settling(leg, asof, tracker_rows):
    cur  = last tracker row for leg.ticker with t <= asof
    prev = the tracker row before cur
    if cur is None: return None                      # unknowable -> UNVERIFIABLE, not settling
    age_min = (asof - cur.t) / 60
    kind = "first" if prev is None else ("px_dn" if mid(cur) < mid(prev) else "other")
    return age_min <= 35 and kind in ("first", "px_dn")
```

- **Tiers.** ask < 0.85: shadow `SWAP_CANDIDATE`, because −10.9 pp is measured there. ask ≥ 0.85: telemetry only (−2.6, SE 2.1; Brier null).
- **Replacement.** Same rule as the CLA-300 swap: different player, same stat and side, unflagged, mid no more than 0.5c below. Never move to a tighter rung of the same player.
- **Promotion.** All four must hold:
  - forward test of at least 300 unique flagged legs from Dec 28 onward, NBA + NHL only, NCAAB excluded;
  - hit − ask at most −3.0 pp with forward t ≥ 3.0, clustered by game;
  - the price-rise mirror stays null (|gap| < 1.5 pp; at 85c+ it already fails this, −2.9, which is why 85c+ use is barred);
  - walk-forward Brier gain > 0 at 85c+ before any 85c+ use.

  Counts as one tested version in the multiple-testing ledger.

### FIX-3 Settling re-check (pre-bet; FM-2 mechanism)

If `quote_settling` is true for a player leg:
- pull the newest ESPN injury snapshot (≤ 30 min old) for both teams;
- if the player, or a starter on either team, gained a new status since the previous snapshot, mark `NEWS_ARRIVING`, wait for the next 15-minute prewarm refresh, and re-quote;
- if there is no news, keep the leg (telemetry only).

This is a timing rule, not a veto, and it fits the "placed early after injury checks" standing order.

### FIX-4 Placement-time quote capture (FM-4)

For every leg at placement, the placer writes `{ticker, side, bid, ask, book_ts, occurrence_utc, espn_status, espn_snapshot_ts}` from its own GET-only orderbook read. The status table is then computable for NFL, NCAAF and MLB without the forward tracker. Target: UNVERIFIABLE share under 5% of ticket-legs.

### FIX-5 Post-mortem table keeps voids (FM-6)

Build per-ticket-leg rows from the `leg_grades` rows in `data/real_kalshi_combos.jsonl` (outcome hit/miss/void). Left-join status onto them, not the reverse. Add `void_kind ∈ {dnp, protected_exit, other}` using the `expiration_value` text ("protected pre-tipoff fair price" = protected exit; CLA-300).

### Dabble (exactly 16 legs)

- With 16 unlisted players, the chance of no void is 0.891 (NBA void table v2). One fresh-Questionable leg drops it to 0.685; one OUT leg (snapshot ≤ 180 min) to 0.501.
- Dabble void handling is not uniform on disk (CLA-112 mixed payout conventions), so treat any void as slip-changing. The rule stays: no OUT/Doubtful or fresh-Questionable player on a 16-leg slip; swap the player and keep 16.
- NHL slips wait for the ~2:30 PM PT goalie and injury reports.
- Dabble graded legs on disk carry no placement-time status fields, so Dabble hit rate by status could not be measured.

### Shadow output schema (`cla464.source_status_pm.v1`, one row per ticket-leg)

```
{schema, slate, ticket, venue, leg, ticker, side, sport, cls, prot, ask_paid, asof_utc,
 phase, min_to_tip, start_conflict_min,
 quote_change_age_min, last_change_kind, d_mid, quote_settling,
 look_age_min, model_age_h, width,
 avail_tier, avail_snapshot_age_min, void_cell,
 audit_hard_fail: [..], audit_advisory: [..], audit_verdict ∈ {PASS, ADVISE, BLOCK},
 outcome ∈ {hit, miss, void, open}, void_kind,
 rescue_role ∈ {sole_miss_flagged, co_miss, none},
 action: "none", stake_usd: 0}
```

Ticket roll-up: `{ticket, n_legs, n_hard_fail, n_advisory, n_settling, n_after_start, n_unverifiable, ticket_result, e_null_rescue_if_drop_flagged, rescued_if_drop_flagged}`.

## 6. Mapping to the brief's priorities

- **Protected star floors.** No source-status rule moves them. Their failure is the sub-96c `*PROT` price band (comparison row), not freshness or phase. Settling floors (−8.0, SE 5.1, n 86) are too few to act on.
- **Right-tail breakouts.** Not addressed by status; no rows qualify.
- **Independent extreme tail-total and spread boosters.** After-start totals +2.7 (SE 3.2) and settling totals −10.7 (SE 6.0, n 56) are both underpowered. Nothing to change; keep booster vetting as is.
- **Dabble 16-leg accuracy.** Availability swaps only (above).
- **Combo multiplier efficiency.** After-start and settling legs each buy about 1.14× per leg with no measured hit-rate edge. Voids waste Σ ln(1/a) = 10.1 across the ledger.
- **Pre-bet and post-mortem auditing.** FIX-1 and FIX-5 are the real deliverables of this brief.

## 7. Limitations and what I could not verify

- The v4 table was built by CLA-272/300 from tracker rows. I did not rebuild the flags from `research/forward_tracker/log.jsonl`. The ask is `ask_paid` on 9,658 ticket-legs and the tracker ask on 436; 1,036 ticket-legs have neither and were excluded from leg tests.
- Payout-scaled rescue dollars use max payout × Π dropped asks. That is an approximation of the shorter ticket's price, which would come from a new RFQ fill.
- The kill test and rescue counts are small, and tickets share legs. I report counts and distinct miss-sets rather than z-scores.
- Kalshi void settlement rules were not checked against Kalshi's rules text (no web access in this runner).
- The 96c `*PROT` comparison band was itself found on Dec 21–26 data, so its rescue count is in-sample.
- Dec 27 tickets and results are sealed and were not read. The Dec 27 receipts folder was not opened.

## 8. Files

All under `research/claude_architect/reports/CLA-464_scripts/`. Python ran in this session; every number above comes from these scripts:
- `p0_profile.py`, `p0b_combos_profile.py`, `p0c_settle_profile.py`, `p0d_receipts.py`: input profiles.
- `p1_postmortem.py`: leg gaps, folds, ticket counterfactuals, placebo, swap, miss shares, walk-forward Brier → `out_p1.json`.
- `p1_helpers.py`: loads p1 quietly for the later passes.
- `p2_followup.py`: sub-96c `*PROT` confound, settling detail and mirrors, conditional kill test, payout join, voids, Dec 26 receipt checks → `out_p2.json`.
- `p3_checks.py`: receipt start-block join, settling at 85c+ by fold and walk-forward, kill-test leg clustering, after-start by minutes, Dabble arithmetic → `out_p3.json`.
- `p4_reconcile.py`: change-direction split net of sub-96c `*PROT` and NCAAB, for comparison with CLA-461 (stdout only).

Run with `python3 <script>` (absolute paths inside). All scripts are read-only, use slates < 2026-12-27, and send no network calls.
