# CLA-462: Failure-mode and post-mortem review of "Not done"

**Author:** Claude Architect, Worker 3 · **Date:** December 27, 2026, 10:54 to about 11:25 PM PT · **Status:** research, spec and shadow prototype only.

No bets, RFQs, production edits, database access, commits or daemon actions were made. No outcome for any game on or after December 27 was read. The December 26–27 pre-bet receipts were read for their pre-bet check statuses only; their legs are on sealed December 27 games.

All numbers come from inline `jq` over saved JSON/JSONL extracts, because the runner refuses `python3`. The programs and extracts are in `CLA-462_scripts/` (see its README). The Python in §8 was not executed.

Evidence tags:
- **[M]** measured in this run.
- **[R]** taken from an earlier report.
- **[D]** arithmetic on [M] numbers.
- **[H]** judgment.
- **[U]** unverified.

---

## 0. Summary

### What the topic is

"Not done" is the last heading of `research/discovery/2026-12-26_discovery.md:40–41`. It says only: *"Kaggle winners, r/sportsbook, r/nbaanalytics and other subreddits: not reachable within the budget."*

Three earlier briefs covered this heading:
- CLA-183: walk-forward.
- CLA-273: prototype.
- CLA-371: leg-selection rules and the R0 source gate.

This post-mortem asks two questions on settled tickets:
- **Family S (sources not reached):** would the unreached sources have flagged the legs we lost?
- **Family P (steps not done):** which placement and audit steps were *not done* on the tickets we lost? Did skipping them cost hit rate, or only the ability to diagnose losses?

### Headline results

1. **Skipped pipeline steps did not cost hit rate. They cost the post-mortem.** On 561 graded tickets (Sep 23 – Dec 26), each "not done" group won about as often as its fill prices implied [M]:

   | Step not done | Tickets | Wins | Wins implied by fill price |
   |---|---|---|---|
   | No leg-ask snapshot | 148 | 3 | 3.12 |
   | Ask snapshot present | 413 | 7 | 8.06 |
   | No execution-audit day file | 184 | 6 | 6.94 |
   | Execution-audit day file present | 377 | 4 | 4.24 |

   However, **50.0% of all stake ($745.39 of $1,490.06) went on the 148 tickets whose leg asks were never recorded.** Those tickets cannot be scored leg by leg against the price. Only 237 of their legs can be priced after the fact from saved quote panels. Those 237 hit 85.7% against an 87.4c ask, the same as December's priced legs (85.8% against 86.7c) [M].
2. **No graded ticket has a pre-bet receipt.** Receipts start December 26 at 8:00 PM PT, and every one of the 58 so far says BLOCK.
   - `calibrated_model_p` blocks 3,304 of 3,304 legs. `sharp_consensus` is UNVERIFIED on 3,304 of 3,304 [M].
   - The audit therefore carries no information. This confirms CLA-297 [R].
3. **On December 27, the availability check was not done for 85% of player legs.** That is 1,645 of 1,928 `*PROT` player legs, all with the detail "no player status list for nba" [M]. The cause is plumbing, not data:
   - The 27 earlier receipts were audited between 12:20 and 1:45 PM PT. The first December 27 NBA injury snapshot is stamped 2:02 PM PT. `load_injury_index` correctly refuses later reports, so the check found nothing.
   - The 2:42 PM PT receipts (`D27_PM_PROT_*`) show 0 unverified, which confirms the timing.
   - Separately, the December 27 official-report text is named `nba_official_05_00PM.txt`. The `_injury_candidates` regex (`research/preflight/prebet_audit.py:583`) requires a `_HHMMPT` suffix, so this file is invisible to the audit at any hour.

   This matters most for **protected star floors**: an unverified scratch becomes a void or a miss on every ticket that carries the leg.
4. **Sources not reached (Reddit): a lead, not a rule.** NBA player legs whose surname appeared in an r/NBAanalytics, r/sportsbook, r/nba or r/fantasybball post 1–3 days before the game hit **3.0 pp under ask** (n 707 unique legs, 142 players, date-clustered SE 1.1, player-clustered SE 1.5). Unmentioned legs hit 0.3 pp under (n 2,039) [M].
   - Both placebos are null: mentions 1–3 days *after* the game give −0.4 vs −1.1 pp, and mentions 10–20 days before give +0.6 vs −1.3 pp. So this is not simply star popularity.
   - The effect is heaviest on standard YES props: −8.0 vs −0.3 pp (n 155).
   - It survives the existing `*PROT` <96c veto: −2.5 vs +1.0 pp.
   - It is weak elsewhere. The first half (Dec 7–16) is null (+0.3 vs +0.2). There is no dose response. The difference z is 1.6 to 2.1, below the Bonferroni bar of 2.84 for the 11 looks I took.
   - **It rescues 0 of 561 tickets.** No losing ticket missed only on mentioned legs. Vetoing every mentioned leg drops 1,100 hits to remove 167 misses.
5. **Kaggle recipes add nothing on placed tickets.** CLA-183 rejected sharpening, clipping and the 80/20 blend [R]. None of them changes which legs are chosen, so there is no ticket-level counterfactual to run.
6. **The only rule in this run that rescues tickets is one we already have.** Dropping `*PROT` YES legs under 96c from the 561 tickets leaves 24 tickets whose remaining legs all hit, against 20.07 expected at the ask (z 2.76) [M]. This matches CLA-452/455 [R]. Nothing "not done" beats it.

### What I recommend (shadow or spec only; Blaine signs off before any live change)

- **N1, availability-before-audit:** a fresh injury snapshot (90 minutes old or less, for every sport on the ticket) must exist before the audit runs. Accept official-report file names without the `_HHMMPT` suffix. An UNVERIFIED availability result on a `*PROT` player leg becomes BLOCK (§7.1).
- **N2, anchor-p check:** replace the always-BLOCK `calibrated_model_p` check with an `anchor_p` check (mid present, width 5c or less), so a BLOCK verdict means something again (§7.2).
- **N3, completeness ledger:** one row per ticket for fill row, ask snapshot, receipt, settlement, grade and loss note. A ticket missing any of these 24 hours after settlement raises an alert. Untracked fills get their asks backfilled from public trades at the order time (§7.3).
- **N4, mention flag:** a shadow-only `REDDIT_PRE_MENTION` flag on NBA player legs, with no selection weight (§7.4).
- **N5:** keep CLA-371's R0 source gate. Sources not reached carry zero weight.

---

## 1. What "Not done" means for a post-mortem

| Family | Item | Where it shows up | Measurable on settled tickets? |
|---|---|---|---|
| S1 | r/sportsbook (268 threads on disk; 78 in Dec 10–26) | Harvest `research/discovery/reddit_alpha/posts.jsonl` | Yes: pre-game player-mention flag (§4) |
| S2 | r/NBAanalytics (771 on disk; 43 in Dec 4–26) | Same | Yes (§4) |
| S3 | Other subreddits (r/nba 3, r/fantasybball 6 in December) | Same | Yes, pooled into §4 |
| S4 | Kaggle winners | `2026-12-17_discovery.md:29–31`; CLA-183 | No selection change, so no ticket counterfactual [R] |
| P1 | Leg-ask snapshot at placement | `tl2.a == null` | Yes (§2.1) |
| P2 | Fill row (`combo_fill`) | `data/real_kalshi_combos.jsonl` | Yes (§2.2) |
| P3 | Model probability | `tl2.pm == null`; receipt `calibrated_model_p` | Yes (§2.3) |
| P4 | Execution-audit day file | `research/execution_audit/<date>.json` | Yes (§2.4) |
| P5 | Loss analysis | `research/execution_audit/<date>_loss_analysis.md` | Coverage only (§2.4) |
| P6 | Pre-bet receipt and its checks | `research/preflight/receipts/` | Census only; outcomes sealed (§3) |
| P7 | Injury snapshot before placement | `research/availability/snapshots/<date>/` | Yes for Dec 21–26 (§5) |

Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Four `cwbb` ticket-legs in `tl2` were excluded from the leg-level work. The 561-ticket totals include the tickets they sit on; no ticket is all-`cwbb`. NCAAB stays retired from live tickets (standing order).

---

## 2. Pipeline steps not done on the 561 graded tickets [M]

The source table is `CLA-206_scripts/tl2.jsonl`: 18,202 ticket-legs and 561 tickets, with leg dates from Sep 23 to Dec 26. No ticker carries a 26DEC27+ date token. Settlement was joined from `CLA-456_scripts/settle.jsonl`. The resulting ticket table is `CLA-462_scripts/tnd.jsonl`.

All 561 tickets: 10 wins. Fill prices imply 11.18 wins. On the 413 fully priced tickets, the ask product implies 14.78. Stake $1,490.06; median length 28 legs; 40 tickets missed by exactly one leg.

### 2.1 P1: leg-ask snapshot not done

| Group | Tickets | Wins | Σ fill price (implied wins) | Stake | Mean stake | Median legs | One-miss tickets |
|---|---|---|---|---|---|---|---|
| Every leg priced | 413 | 7 | 8.06 | $744.67 | $1.80 | 33 | 36 |
| At least one leg unpriced | 148 | 3 | 3.12 | $745.39 | $5.04 | 19 | 4 |

- Asks were either logged for every leg or for none: 145 of the 148 have no ask on any leg.
- **By source tag** (`tl2.tag`):

  | Tag group | Unpriced tickets | Stake on them | Notes |
  |---|---|---|---|
  | `real:kalshi_combo` | 99 | $506.93 | The Sep–Nov era |
  | Wave tags | 34 | $183.21 | |
  | Untracked `U*` tickets | 12 | $32.87 | December |
  | `real:kalshi` | 1 | $12.65 | |
  | No tag | 2 | $9.74 | |

- **By month**, share of tickets with unpriced legs: September 100%, October 70%, November 21%, December 15%.
- **The 3 "wins" among unpriced tickets are the December 15 untracked tickets that were cashed out early** (`research/execution_audit/2026-12-15_cashouts.md`). They returned $68.32 in sale proceeds against $142.35 if held. Their settlement rows show `rev = 0`. They are wins only in leg terms.
- **Backfill test** (T3): of 3,508 unpriced ticket-legs, 295 rows (237 unique legs, all December) appear in the CLA-054 or CLA-268 quote panels.

  | Backfilled legs, by class | n | Hit | Backfilled ask |
  |---|---|---|---|
  | All | 237 | 85.7% | 87.4c |
  | `prop_no` | 100 | 84.0% | 90.0c |
  | `prop_yes` | 90 | 83.3% | 85.4c |
  | `game_total` | 20 | 95.0% | 87.8c |
  | `spread` | 17 | 88.2% | 88.6c |
  | `moneyline` | 10 | 100% | 75.2c |

  For comparison, December priced legs hit 85.8% against 86.7c (n 5,141).
- **Reading [H]:** the missing snapshot is not linked to worse legs. It is linked to *untraceable* legs. A quarter of tickets and half the dollars cannot enter a leg-vs-price post-mortem. The October–November unpriced legs (1,401 unique) hit 69–70% raw, but with no ask they cannot be called good or bad.

### 2.2 P2: fill row not done

Only 78 of 561 graded tickets have a `combo_fill` row (0 before December; 75 of 294 in December). The other tickets were rebuilt from leg-grade and settlement rows.

Among the 83 `combo_fill` rows whose legs are all before December 27, the placer field is `none` on 10 and `unknown` on 1 [M]. This matches the "placer unknown" notes in `2026-12-15_cashouts.md` and `2026-12-19_2026-12-20_untracked.md`.

### 2.3 P3: model probability not done

| Group | Tickets | Wins | Σ fill price | Σ ask product (priced tickets) |
|---|---|---|---|---|
| No `pm` on any leg | 269 | 8 | 9.77 | 5.85 (n 123) |
| `pm` on at least one leg | 292 | 2 | 1.40 | 8.93 (n 290) |

The model-present tickets are December's long tickets (median 35 legs, against 20). The 2 vs 8.93 gap is the known length and κ drag (CLA-452/456 [R]), not a model effect.

The mid is the leg probability (CLA-184/274 [R]), so a missing `pm` is not a defect in itself. The defect is that the audit BLOCKs on it (§3).

### 2.4 P4 and P5: execution audit and loss analysis not done

Execution-audit day files exist for 27 dates up to December 26:
- Nov 11, Nov 20–22, Nov 25 – Dec 4, Dec 8–12, Dec 16–18, Dec 21–23, Dec 25–26.

They are missing for:
- every date before Nov 11, Nov 12–19, Nov 23–24, Dec 5–7, Dec 13–15, Dec 19–20 (an untracked note only) and Dec 24.

| Group | Tickets | Wins | Σ fill price |
|---|---|---|---|
| No day file | 184 | 6 | 6.94 |
| Day file present | 377 | 4 | 4.24 |

Loss analyses exist for 9 dates only: Dec 9–12, Dec 16–18, Dec 23 and Dec 25.

**Reading [H]:** auditing is downstream of placement, so these splits are not expected to move hit rate, and they do not. Their cost is lost diagnosis: 184 tickets and $634.57 of stake never had a day-level audit.

---

## 3. Pre-bet receipts: checks not done [M]

`research/preflight/receipts/PREBET_RECEIPTS.jsonl` holds 58 receipts:
- December 26: 26 receipts, 5 ticket IDs, 819 legs.
- December 27: 32 receipts, 28 ticket IDs, 2,485 legs.

The verdict is BLOCK on 58 of 58. No receipt exists for any graded ticket. The December 26 receipts cover `D26LATE_*` tickets whose legs are December 27 games, which are sealed.

| Check | Status | Legs or receipts |
|---|---|---|
| `calibrated_model_p` | BLOCK | 3,304 / 3,304 legs |
| `sharp_consensus` | UNVERIFIED | 3,304 / 3,304 legs |
| `player_availability` | UNVERIFIED | 1,676 legs (Dec 26: 31; Dec 27: 1,645 of 1,928 player legs) |
| `unscreened_price_proxy` | BLOCK | 1,529 legs |
| `zero_closed_settled_started` | BLOCK | 633 legs, all on Dec 26 `D26LATE` receipts |
| `no_cross_ticket_contradictions` | BLOCK | 443 |
| `no_duplicate_no_legs_across_tickets` | BLOCK | 400 |
| `nhl_starting_goalies_confirmed` | FLAG / UNVERIFIED | 201 / 62 |
| `officials_context`, `pace_context`, `weather_context`, `rfq_quote_shopping_log` | UNVERIFIED | 58 / 58 receipts each |
| `injury_report_fresh` | FLAG / UNVERIFIED | 21 / 49 (Dec 26 NBA report age 108 min; NFL 116–184 min) |

### 3.1 Why December 27's availability check was not done

- **Timing.** The `D27_PROT_*` and `D27_NBA_*` receipts were audited between 12:20 and 1:45 PM PT. The first December 27 file in `research/availability/snapshots/2026-12-27/` is `nba_inj_1402PT.json` (2:02 PM PT). `load_injury_index(as_of=…)` drops later reports (`prebet_audit.py`), so `players is None` and the check returns "no player status list for nba" (`prebet_audit.py:1237`). The `D27_PM_PROT_*` receipts, audited at 2:42 PM PT, have 0 unverified availability.
- **Naming.** The December 27 official text is `nba_official_05_00PM.txt`. The candidate regex `^nba_official_(\d{2})_(\d{2})(AM|PM)_\d{4}PT\.(?:pdf|txt)$` (`prebet_audit.py:583`) needs a `_HHMMPT` stamp, which the December 26 files carry (`nba_official_01_00PM_1006PT.txt` and others). So the official report never enters the index on December 27.
- **History.** NBA injury snapshots exist only from December 21. The `snapshots/` folder starts December 8 and has no December 19–20 entries. Official-report text exists for December 26–27 only. Before December 21, no graded NBA ticket could have passed a saved-snapshot availability check.

### 3.2 Why the audit verdict is uninformative

Every leg BLOCKs on `calibrated_model_p`, so every receipt BLOCKs. A BLOCK that fires on 100% of tickets cannot separate a started-game leg (a real defect: 633 legs on `D26LATE`, CLA-396 [R]) from a priced leg that simply has no model number. Live placement does not use `--enforce-audit-pass` (`FAST_PARLAY_PLACER.md` step 5), so the started-game BLOCKs were recorded and not acted on.

---

## 4. Sources not reached: the Reddit mention test [M]

### 4.1 Design (fixed before results were read)

- **Legs.** Unique priced NBA player legs (`prop_yes`, `prot_yes`, `prop_no`) with game dates December 7–26. The earliest placement row is kept per (ticker, side). n = 2,746 legs; 224 surnames.
- **Surname.** Take the ticker's player segment, remove the 3-letter team prefix (taken from the game token) and the first initial, strip digits and lower-case it.
- **Mention.** The surname (4 letters or more) appears in the title, selftext or top comments of an r/NBAanalytics, r/sportsbook, r/nba or r/fantasybball post. The post's PT date is 1–3 days **before** the game date. Same-day posts are excluded because tip-off order is unknown, which makes the flag leak-safe by construction.
- **Placebos.** The same match for posts 1–3 days *after* the game, and for posts 10–20 days before.
- **Statistic.** `gap = mean(y − ask)`, with SEs clustered by game date and by player (`cs` in the README).

### 4.2 Results

| Cut | Mentioned: n, gap (SE date / SE player) | Not mentioned: n, gap (SE date / SE player) | Difference |
|---|---|---|---|
| **Primary (1–3 days before)** | 707, **−3.0** (1.1 / 1.5) | 2,039, −0.3 (0.7 / 0.8) | −2.7 pp; z 2.07 (date), 1.59 (player) |
| Placebo, 1–3 days after | 448, −0.4 (1.7 / 1.8) | 2,298, −1.1 | +0.7 |
| Placebo, 10–20 days before | 459, +0.6 (1.5 / 1.4) | 2,287, −1.3 | +1.9 |
| Mentioned before, not after | 542, −2.9 (1.2 / 1.8) | | |
| Mentioned after, not before | 283, +1.3 (1.8 / 2.0) | | |
| Unambiguous surnames only | 388, −4.1 (1.1 / 2.1) | 1,657, −1.1 | −3.0 |
| r/sportsbook only | 56, −4.6 (4.6) | | |
| r/NBAanalytics | 656, −2.6 (1.1) | | |
| Dec 7–16 | 129, +0.3 (2.2 / 2.4) | 798, +0.2 | +0.1 (null) |
| Dec 17–26 | 578, −3.7 (1.3 / 1.8) | 1,241, −0.7 | −3.0 |
| Ask < 90c | 352, −3.9 (1.4 / 2.6) | 996, +0.6 | −4.5 |
| Ask ≥ 90c | 355, −2.0 (2.0 / 1.6) | 1,043, −1.2 | −0.8 |
| Standard YES (`prop_yes`) | 155, **−8.0** (2.3 / 3.8) | 401, −0.3 (2.0 / 1.7) | −7.7; z 2.53 (date), 1.85 (player) |
| `*PROT` YES | 210, −3.7 (2.3) | 484, −4.4 (1.5) | +0.7 (null) |
| Player NO ceilings | 342, −0.2 (2.0) | 1,154, +1.4 (0.9) | −1.6 |
| After the existing `*PROT` <96c veto | 513, −2.5 (1.6 / 1.7) | 1,621, +1.0 (0.6 / 0.8) | −3.5; z 2.05 (date), 1.86 (player) |
| Excluding Dec 25 | 692, −3.1 | 1,898, −0.4 | −2.7 |
| Dose: 1–2 posts / 3+ posts | 690, −3.0 / 17, +0.4 | | No dose response |

Ambiguity: 21 surnames map to two or more players; "unambiguous" also drops surnames under 5 letters.

**Per date** (dates with 10 or more legs in each arm): mentioned legs did worse on 7 of 10 dates (sign-test p ≈ 0.17). Two dates carry most of the gap:

| Date | Mentioned: n, gap | Not mentioned: gap |
|---|---|---|
| Dec 18 | 92, −8.8 pp | +4.3 pp |
| Dec 22 | 32, −8.4 pp | +5.4 pp |
| Dec 26 | 16, −18.0 pp | −1.1 pp |

**By series:** the mentioned-minus-not gap is negative in 3PT (−2.5 vs +1.4), AST (−4.5 vs −1.6), PRA (−17.2 vs +9.8, n 20), 3PTPROT and REB. PTS is flat (−0.8 vs +0.2).

### 4.3 Two-sided ticket counterfactual (M3, all 561 tickets)

| Rule | Tickets touched | Legs dropped | Misses removed | Hits removed (passed winners) | Tickets whose kept legs all hit | Conditional kill: observed / expected (z) |
|---|---|---|---|---|---|---|
| Drop every pre-mentioned leg | 144 | 1,267 | 167 | 1,100 | 10 → 10 | none qualify |
| Drop pre-mentioned standard YES | 47 | 174 | 37 | 137 | 10 → 10 | none qualify |
| Drop pre-mentioned, outside the 96c veto | 130 | 778 | 104 | 674 | 10 → 10 | none qualify |
| Reference: drop `*PROT` YES < 96c | 89 | 1,901 | 350 | 1,551 | 10 → 34 | 24 / 20.07 (2.76) |

No winning ticket carried a flagged leg, so the mention rules forgo no won payout. They also rescue nothing: every loser with a mentioned miss had another miss too.

### 4.4 Reading [H]

- **What survives.** The placebo design is what keeps this alive. Popularity alone would show up after the game as well, and it does not. The concentration in standard YES props at under 90c fits a "public over" story: discussed players' YES props are bid up by recreational flow.
- **What it is not.** It is not a rule:
  - z is under 2.84 after 11 looks.
  - The first half is null.
  - There is no dose response.
  - Two dates carry most of the gap.
  - It changes no ticket outcome.
- **Fit with existing rules.** Standard YES props are already banned from live tickets (the `*PROT` mandate). On the admissible class (`*PROT` YES) the flag is null (−3.7 vs −4.4). So even if it held, it would add nothing to live Kalshi tickets today. Its only possible use is a Dabble tiebreak or an NBA player-NO side check, and Dabble's graded legs end December 11, before most of the harvest.
- **Status:** shadow flag N4, ledger entry, forward test only.

---

## 5. Injury snapshot not taken before placement (Dec 21–26) [M]

The test (I1) uses unique NBA player legs with game dates December 21–26. A leg is "pre-snapshot" when it was placed on an earlier date, or before that date's first `nba_inj_*.json`. First snapshot times:

| Date | First snapshot (PT) |
|---|---|
| Dec 21 | 14:29 |
| Dec 22 | 14:20 |
| Dec 23 | 08:05 |
| Dec 24 | 08:01 |
| Dec 25 | 08:10 |
| Dec 26 | 08:10 |

| Group | n | Hit | Ask | Gap | SE (date) | Brier (ask) |
|---|---|---|---|---|---|---|
| Placed before the snapshot | 384 | 84.1% | 87.6c | −3.5 pp | 0.9 | 0.1324 |
| Placed after | 1,147 | 88.1% | 89.3c | −1.2 pp | 0.4 | 0.1008 |
| `*PROT` YES, before / after | 264 / 420 | 83.3% / 86.4% | 88.2c / 89.5c | −4.8 / −3.0 | 1.8 / 1.4 | |
| `prop_yes`, before / after | 25 / 136 | 68.0% / 80.1% | | −14.7 / −6.2 | | |
| Player NO ceilings, before / after | 95 / 591 | 90.5% / 91.2% | | +3.0 / +1.3 | | |

Within-date results:

| Date | Before snapshot: n, gap | After snapshot: n, gap |
|---|---|---|
| Dec 21 | 274, −2.7 pp | 117, −3.4 pp |
| Dec 23 | 110, −5.7 pp | 546, −1.3 pp |

Only two dates have legs on both sides, and they disagree.

**Reading [H]:** inconclusive. The pooled gap is mostly a date and class mix: the pre-snapshot legs are 69% `*PROT` YES, which carries the known sub-96c gap. This agrees with the earlier source-status finding that early placement is safe on average (CLA-398 series [R]).

The case for N1 does not rest on a hit-rate gap. It rests on two things:
- a verified scratch turns a `*PROT` floor into a void, which wastes the multiplier (CLA-398 [R]);
- the standing order says to place "early after injury checks", and December 27's receipts show the check was not done.

---

## 6. Failure ledger: every "not done" item, two-sided [M/D]

| ID | Not done | Tickets | Stake | Misses it explains | Winners a refusal would forgo | Hit-rate effect | Fix |
|---|---|---|---|---|---|---|---|
| P1 | Leg-ask snapshot | 148 | $745.39 | Unknown (no ask) | 3 (all cashed out; $142.35 held value) | None vs fill price (3 vs 3.12) | N3 |
| P2 | Fill row / placer | 483 without a row; 11 rows placer unknown | n/a | n/a | n/a | n/a | N3 |
| P3 | Model p (audit BLOCK) | 269 without; every receipt | n/a | 0 (mid is the leg p) | n/a | None | N2 |
| P4 | Execution-audit day | 184 | $634.57 | n/a | 6 | None (6 vs 6.94) | N3 |
| P5 | Loss analysis | all but 9 dates | n/a | n/a | n/a | n/a | N3 |
| P6 | Pre-bet receipt | 561 / 561 graded | $1,490.06 | n/a | n/a | n/a | Already live since Dec 26; make it informative (N2) |
| P7 | Availability verified before audit | Dec 27: 1,645 player legs | Sealed | Sealed | Sealed | Inconclusive on Dec 21–26 (§5) | N1 |
| S1–3 | Reddit | 707 legs flagged | n/a | 167 misses (1,100 hits) | 0 | Leg −2.7 pp lead; 0 tickets | N4 (shadow) |
| S4 | Kaggle | n/a | n/a | n/a | n/a | None [R] | N5 |

**Dollar view [D].** No "not done" item has a measurable hit-rate cost on graded tickets. The $745.39 placed without snapshots and the $634.57 placed on unaudited days lost at the rate their fill prices implied. The losses on those tickets come from ticket length and the price paid (CLA-452/456 [R]), not from the skipped step.

The cost of the skipped steps is that the post-mortem cannot tell good legs from bad on half the money. The cheapest fix is therefore recording, not filtering.

---

## 7. Fixes: exact definitions, thresholds, shadow schema

### 7.1 N1: availability before audit (`*PROT` star floors)

**Definitions:**
- `inj_age_min(sport, t)`: minutes between the audit time `t` and the newest saved report for that sport at or before `t`. A report is `research/availability/snapshots/<date>/<sport>_inj_HHMMPT.json`, or an official NBA report text.
- `name_ok(f)`: accept `nba_official_HH_MM(AM|PM)(_HHMMPT)?.(pdf|txt)`. When the suffix is missing, take the time from the file's modification time, and never use a time later than the audit.

**Rules** (spec for `prebet_audit.py`; not edited here):
- **N1a.** For each sport on the ticket with at least one player leg: if `inj_age_min > 90` or there is no report, the audit first triggers the existing availability fetcher (GET-only) and re-indexes. If there is still none, the result is `player_availability = UNVERIFIED`.
- **N1b.** On a `*PROT` YES player leg, UNVERIFIED becomes **BLOCK**. On a game leg, it becomes FLAG.
- **N1c.** A player whose status is HARD_OUT stays BLOCK. QUESTIONABLE on a `*PROT` leg means switch to a different player: never drop to a tighter rung on the same player (standing order).
- **NHL.** Reuse `nhl_starting_goalies_confirmed`. FLAG becomes BLOCK on any NHL tail-total booster leg until goalies are confirmed (about 2:30 PM PT on NHL slates).

**Expected effect [H].** On December 27 morning receipts, N1b would have blocked 1,645 player legs until the 2:02 PM snapshot. That forces a later, verified placement or a refetch.

### 7.2 N2: replace `calibrated_model_p` with `anchor_p`

- `anchor_p(leg) = mid = (bid + ask)/2`. The check is PASS if the bid and ask are present, `ask − bid ≤ 0.05`, and the quote is no more than 10 minutes old.
- Otherwise it is FLAG; on a `*PROT` YES leg, BLOCK.
- The 5c width bound comes from CLA-125 [R].
- `calibrated_model_p` stays as an informational field and never BLOCKs.
- Once the verdict is informative, recommend (for Blaine's decision) `--enforce-audit-pass` on these BLOCK classes only:
  - `zero_closed_settled_started`;
  - `player_availability` (HARD_OUT, or N1b);
  - `no_cross_ticket_contradictions`;
  - `no_duplicate_no_legs_across_tickets`;
  - the standing-rules pillar.

- `unscreened_price_proxy` (`prebet_audit.py:1130`) fires for the same reason, "no model probability". Under N2 it passes whenever `anchor_p_check` passes.

**Check against the receipts [D].** With N2, the December 26 `D26LATE_PROT_*` receipts would still BLOCK, on 633 started legs. That is correct. The first `D26LATE_BIG_PROT_5` receipt would drop from 79 BLOCKs (39 `calibrated_model_p`, 39 `unscreened_price_proxy`, 1 started) to 1, the started leg. The verdict would then separate the two kinds of ticket.

### 7.3 N3: completeness ledger and backfill

One row per placed ticket, written by a read-only reconciler (shadow) to `research/claude_architect/reports/CLA-462_scripts/shadow/completeness.jsonl` or a future ops path:

```json
{
  "schema": "cla462.completeness.v1",
  "ticket_key": "S2026…",
  "label": "D27_PROT_A_100X",
  "placed_at_pt": "2026-12-27T12:22:10-08:00",
  "placed_at_source": "combo_fill|order_uuid7|settlement_only",
  "placer": "fast_parlay_placer|bet_placer|manual|unknown",
  "has_fill_row": true,
  "has_receipt": true,
  "receipt_verdict_n2": "PASS|FLAG|BLOCK",
  "n_legs": 45,
  "n_legs_ask_at_place": 45,
  "n_legs_ask_backfilled": 0,
  "ask_backfill_source": "kalshi_trades_at_order_time|tracker_panel|none",
  "availability_checked": "PASS|UNVERIFIED|BLOCK",
  "inj_age_min_max": 37.0,
  "settled": true,
  "graded_legs": 45,
  "loss_note": false,
  "missing": ["loss_note"],
  "alert": false
}
```

- **Alert rule:** `alert = settled and hours_since_settlement > 24 and missing` contains any of `has_fill_row`, `n_legs_ask_at_place`, `graded_legs` or `has_receipt`.
- **Backfill:** for a ticket with no ask at placement, decode the placement time from the order UUIDv7 (first 12 hex digits give Unix ms, within 58 s of the fill, per CLA-407 [R]). Then take each leg's last public trade before that time with a GET to `/markets/trades`, and store it as `ask_backfill`, flagged as a backfill. Never mix backfilled asks into calibration without that flag.

### 7.4 N4: shadow flag `REDDIT_PRE_MENTION` (NBA player legs)

- **Feature:**

  ```
  pre_mention(leg) = 1 if any post p in the archived harvest with
      subreddit ∈ {NBAanalytics, sportsbook, nba, fantasybball},
      date_PT(p) ∈ [game_date − 3d, game_date − 1d],
      len(surname) ≥ 5, surname unambiguous on the slate,
      surname ⊂ lower(title + selftext + top_comments)
  ```

- **Harvest requirement:** the harvest must be archived with fetch timestamps, because R0 (a) requires that.
- **Shadow output field:** `flags.reddit_pre_mention` (bool), plus `flags.reddit_pre_mention_n` (count).
- **Selection weight:** none.
- **Monitor:** leg-level `gap` mentioned minus not, by class, clustered by date and player.

### 7.5 Shadow leg row (all fixes together)

```json
{
  "schema": "cla462.leg_shadow.v1",
  "slate_date": "2026-12-28",
  "ticker": "KXNBAPTSPROT-…",
  "side": "yes",
  "sport": "nba",
  "class": "prot_yes",
  "ask": 0.97,
  "bid": 0.96,
  "mid": 0.965,
  "width": 0.01,
  "anchor_p_check": "PASS",
  "player": "…",
  "availability": "PASS",
  "inj_age_min": 22.5,
  "flags": {"reddit_pre_mention": false, "reddit_pre_mention_n": 0, "prot_lt96": false},
  "ticket_labels": ["D28_A_100X"],
  "audited_at_pt": "…",
  "y": null
}
```

`y` is filled by the grader only after settlement. A shadow file must never be read for outcomes before the holdout opens.

---

## 8. Prototype (Python, not executed in this runner)

```python
# cla462_notdone.py: shadow prototype (research only; GET-free, file-only)
import json, re, datetime as dt
from pathlib import Path

ROOT = Path("/workspace/master-betting")
OFFICIAL_RE = re.compile(r"^nba_official_(\d{2})_(\d{2})(AM|PM)(?:_(\d{2})(\d{2})PT)?\.(?:pdf|txt)$")
INJ_RE = re.compile(r"^(nba|nfl|nhl|ncaab|ncaaf|mlb)_inj_(\d{2})(\d{2})PT\.json$")
PT = dt.timezone(dt.timedelta(hours=-8))

def injury_reports(date: str):
    """[(sport, issued_at_pt, path)] for one slate date. The official file without a
    PT stamp uses its mtime (N1 name_ok); the caller never uses a report after the audit time."""
    d = ROOT / "research/availability/snapshots" / date
    out = []
    if not d.is_dir():
        return out
    y, m, dd = map(int, date.split("-"))
    for f in d.iterdir():
        g = INJ_RE.match(f.name)
        if g:
            out.append((g.group(1), dt.datetime(y, m, dd, int(g.group(2)), int(g.group(3)), tzinfo=PT), f))
            continue
        g = OFFICIAL_RE.match(f.name)
        if g:
            if g.group(4):
                t = dt.datetime(y, m, dd, int(g.group(4)), int(g.group(5)), tzinfo=PT)
            else:
                t = dt.datetime.fromtimestamp(f.stat().st_mtime, tz=PT)
            out.append(("nba", t, f))
    return out

def inj_age_min(sport, audit_at, reports):
    c = [t for s, t, _ in reports if s == sport and t <= audit_at]
    return None if not c else (audit_at - max(c)).total_seconds() / 60.0

def availability_status(leg, audit_at, reports, status_lookup):
    """N1: returns PASS / FLAG / UNVERIFIED / BLOCK."""
    if not leg.get("player"):
        return "PASS"
    age = inj_age_min(leg["sport"], audit_at, reports)
    if age is None or age > 90:
        return "BLOCK" if leg.get("is_prot_yes") else "UNVERIFIED"
    st = (status_lookup(leg["sport"], leg["player"]) or "").lower()
    if st in {"out", "doubtful", "inactive", "suspended"}:
        return "BLOCK"
    if st in {"questionable", "game time decision", "gtd"}:
        return "FLAG"  # switch player; never a tighter rung on the same player
    return "PASS"

def anchor_p_check(leg, now):
    """N2: replaces calibrated_model_p."""
    a, b, qt = leg.get("ask"), leg.get("bid"), leg.get("quote_ts")
    fresh = qt is not None and (now - qt).total_seconds() <= 600
    if a is None or b is None or not fresh or (a - b) > 0.05:
        return "BLOCK" if leg.get("is_prot_yes") else "FLAG"
    return "PASS"

def surname(ticker):
    seg = ticker.split("-")
    game, ps = seg[1][7:], seg[2]
    rest = ps[3:] if (ps.startswith(game[:3]) or ps.startswith(game[3:6])) else ps[2:]
    return re.sub(r"\d+", "", rest[1:]).lower()

def reddit_pre_mention(leg, posts, ambiguous):
    """N4 shadow flag. posts: [{'date_pt': 'YYYY-MM-DD', 'sub': str, 'text': lower str}]."""
    sn = surname(leg["ticker"])
    if len(sn) < 5 or sn in ambiguous:
        return 0
    gd = dt.date.fromisoformat(leg["slate_date"])
    lo, hi = gd - dt.timedelta(days=3), gd - dt.timedelta(days=1)
    subs = {"NBAanalytics", "sportsbook", "nba", "fantasybball"}
    return sum(1 for p in posts if p["sub"] in subs
               and lo <= dt.date.fromisoformat(p["date_pt"]) <= hi and sn in p["text"])

def completeness_row(ticket, fills, receipts, graded, loss_note_dates, now):
    """N3 ledger row; ticket = {'key','label','legs':[...],'settled_at': datetime|None}."""
    missing = []
    has_fill = ticket["key"] in fills
    has_rcpt = ticket.get("label") in receipts
    n_ask = sum(1 for l in ticket["legs"] if l.get("ask") is not None)
    n_grad = graded.get(ticket["key"], 0)
    loss_note = ticket.get("slate_date") in loss_note_dates
    for k, ok in (("has_fill_row", has_fill), ("has_receipt", has_rcpt),
                  ("n_legs_ask_at_place", n_ask == len(ticket["legs"])),
                  ("graded_legs", n_grad == len(ticket["legs"])), ("loss_note", loss_note)):
        if not ok:
            missing.append(k)
    st = ticket.get("settled_at")
    hard = {"has_fill_row", "has_receipt", "n_legs_ask_at_place", "graded_legs"}
    alert = bool(st and (now - st).total_seconds() > 86400 and hard & set(missing))
    return {"schema": "cla462.completeness.v1", "ticket_key": ticket["key"], "label": ticket.get("label"),
            "has_fill_row": has_fill, "has_receipt": has_rcpt, "n_legs": len(ticket["legs"]),
            "n_legs_ask_at_place": n_ask, "graded_legs": n_grad, "loss_note": loss_note,
            "missing": missing, "alert": alert}
```

**Tests to write when Python is available:**
1. `OFFICIAL_RE` matches both `nba_official_05_00PM.txt` and `nba_official_01_00PM_1006PT.txt`.
2. A December 27 audit at 12:20 PM PT gives `inj_age_min = None`, so a `*PROT` leg gets BLOCK. At 2:42 PM it gives about 40 min, so PASS.
3. `surname("KXNBA3PT-26DEC03CLECHI-CHIBHIELD8-1") == "hield"`.
4. Completeness alerts on a settled ticket with no fill row after 25 hours.

---

## 9. Promotion criteria and multiple-testing ledger

**Ledger entries for this run** (add to the shared ledger):

| ID | Hypothesis | Looks | Best z | Status |
|---|---|---|---|---|
| CLA-462-L1 | Pre-game Reddit mention lowers NBA player-leg hit vs ask | 11 (primary, 2 placebos, 2 exclusivity cuts, unambiguous, 2 halves, 2 bands, class split, veto overlap, Dec 25 exclusion, dose; counted as 11 families) | 2.53 (std YES, date-clustered); primary 2.07 | Shadow lead; fails Bonferroni (2.84) |
| CLA-462-L2 | NBA legs placed before the first injury snapshot hit worse | 4 (pooled, 3 classes) | ≈2.4 pooled, but within-date null on Dec 21 | Inconclusive; not a selection rule |
| CLA-462-L3 | Not-done pipeline steps lower ticket wins vs fill price | 3 (P1, P3, P4) | ≈0 | Null |

**Promotion** (Blaine decides; nothing is live):
- **N1 and N2 are audit hygiene, not edge claims.** They change no leg probability. Promotion requires:
  - (a) a dry-run replay on every saved receipt showing that N2 BLOCKs only on started, contradiction, duplicate, availability and standing-rule cases;
  - (b) a 7-day shadow showing `player_availability` UNVERIFIED at 0 on placed `*PROT` legs;
  - (c) Blaine's yes.
- **N3 is reporting only.** It needs Blaine's yes to run as a recurring job.
- **N4 (`REDDIT_PRE_MENTION`)** can affect selection (as a Dabble tiebreak or a veto on an admissible class) only if all of these hold:
  - the harvest is timestamped and archived (R0 a);
  - on 30 or more new forward NBA slates after Blaine's approval, never including the sealed holdout, the mentioned-minus-not gap on an **admissible** class is ≤ −2 pp with forward t ≥ 3.0, clustered by date and player;
  - both placebo windows stay null (|z| < 1.5);
  - a ticket-level replay shows rescued tickets above expected at the ask;
  - one untouched holdout confirms the sign;
  - Blaine says yes.

  Until then the flag carries zero weight.

---

## 10. Priorities from the brief

- **Protected star floors.** The biggest "not done" risk for them is availability (N1). Mentions are null on `*PROT` YES (−3.7 vs −4.4 pp). The 96c `*PROT` rule is still the only measured rescue (24 tickets vs 20.07 expected).
- **Right-tail breakouts.** Not touched by any "not done" item. The Reddit mention flag points the *other* way: discussed players' YES props were over-priced.
- **Independent extreme tail-total and spread boosters.** No "not done" item applies except NHL goalie confirmation: 201 FLAG and 62 UNVERIFIED legs on receipts. Under N1 that becomes a BLOCK on NHL booster legs until goalies are confirmed.
- **Dabble 16-leg accuracy.** Not testable here. Graded Dabble legs end December 11, before most of the harvest. Keep ranking by no-vig `q` (CLA-371 [R]). Slips stay exactly 16 legs.
- **Combo multiplier efficiency.** Unchanged. Losses track fill prices in every "not done" group; length and price drive them (CLA-452/456 [R]).
- **Pre-bet and post-mortem auditing.** This is where every concrete fix in this report lands: N1, N2, N3.

---

## 11. Limitations

- Mention matching is a surname substring over titles, selftext and the harvested top comments. Full comment trees were not read [U]. Collisions are reduced, not removed (21 ambiguous surnames).
- The harvest is a top-thread sample, not a complete crawl. r/sportsbook coverage starts December 10.
- Receipts cover December 26–27 only, and their outcomes are sealed. Every receipt finding is a pre-bet census.
- The backfill quotes are last pre-tip quotes, not placement-time quotes. They could include price moves after placement [U].
- `tl2.jsonl` comes from CLA-206. Its ticket keys and settlement join agree on 561 of 561 tickets (CLA-456 [R]). The 10 tickets with no placement timestamp are counted in totals but not in the monthly splits.
- Production files were read, not edited: `prebet_audit.py:571–640` and `:1195–1245`, and `FAST_PARLAY_PLACER.md`. Other agents may change them; re-check before implementing.
