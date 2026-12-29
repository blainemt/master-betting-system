# CLA-411 — Failure-mode and post-mortem review: QB scramble rate vs man coverage

Chief Quant & Pre-Live Auditor (Claude). Written 2026-12-27, 9:30–9:50 PM PT. Research only: no database, production file, order, RFQ, daemon, git state or secret was touched. No result for a game dated December 27, 2026 or later was opened (the panel builder drops those legs before it reads any grade). Catalog item NFL-06 (`research/discovery/niche_micro_stats_catalog.md:44`). This is the fourth brief on the stat, after CLA-132 (validation, reject), CLA-222 (shadow prototype) and CLA-317 (leg-selection rules).

## Executive summary

1. **This stat explains almost none of the settled losses.** 199 graded Kalshi tickets carried NFL legs (Sep 28 to Dec 26). Only 3 won at settlement. The median ticket had 30 legs and 6 misses. Legs tied to a quarterback (rushing, passing, QB touchdown) account for 64 of 636 NFL ticket-leg misses (10%) and 5% of all 1,274 misses on those tickets. No rule built on this topic, or on the earlier briefs, would have turned a settled loss into a win: every losing ticket also missed on legs no rule touched.
2. **The mechanism fails its first forward test with true labels.** The 2026 play-by-play now on disk has the real `qb_scramble` flag. Across 427 team-games, a man-heavy opponent (2025 labels) changed scrambles by +0.045 per SD (z 0.62). The interaction with the quarterback's scramble rate was −0.012 (z −0.35). High scramblers scrambled at 0.99 of expectation against man-heavy defences and 0.98 against zone-heavy ones. No probability shift is justified.
3. **Scrambles, not designed runs, decide QB rushing props.** In 2026, 90–100% of starter games that went over a rushing rung (15 to 50 yards) got there only on scramble yards. Designed runs averaged 0.6 to 2.9 yards a game by scramble bucket. Ceiling risk is therefore scramble variance, and scramble variance is not predictable from coverage.
4. **The strongest failure mode is stacking one quarterback's passing output [M].** When a ticket held a QB passing YES leg plus his own receivers' YES floors from the same game, the extra legs hit 62.0% against an 84.8% ask (50 distinct priced legs, 10 games, game-clustered z −2.15). The Dec 21 Mahomes game (109 passing yards) failed 3 yardage rungs and a TD leg together. Rule T1 (keep one leg per QB passing cluster) is the main fix proposed here.
5. **QB passing YES floors are calibrated only when priced at 85c+ before kickoff [M, in-sample].** Passing legs that clear every flag hit 87.5% against an 88.8% ask (48 legs). Flagged ones hit 68.0% against 82.9% (25 priced legs, plus 44 legs with no recorded ask). The scramble bucket cuts the wrong way for the theory: high scramblers' passing floors went 7 for 7.
6. **Corrections to CLA-317 [M].** Allen 30+ rushing YES (Dec 25) was placed at 3:16 PM PT, 107 minutes after kickoff, so it was an in-game leg, not "date only". The two Dec 25 "winners" holding Darnold 20+ rushing NO ($364.27 and $97.25) were cash-outs that lost at settlement, 44 of 45 legs. CLA-317's receiver-floor lead (top-third scramblers −6.1 pp at 90%+) does not reproduce on placed legs (+0.7 pp all asks; 7 of 8 at 90c+). Its man-heavy NO-ceiling veto does not reproduce in the 2026 test season either (−0.2 pp at a 90% rating).
7. **Recommendation:** keep `p_shift = 0` for scramble × man. Adopt nothing live. Paper-test T1 and the QB-passing price gate (F3), and log them in the shadow schema `cla411.qb_scramble_postmortem.v1` (§8). Protected Picks stay on, `*PROT` stays mandatory on every YES player prop, and Dabble slips stay at exactly 16 legs. No rule here reaches the promotion bar (forward t ≥ 3.0).

Evidence labels: **[M]** measured in this run (program in §11), **[C]** cited from an earlier report, **[P]** proposed, not tested, **[H]** hypothesis.

---

## 1. Scope, data and timing guards

| Source (read-only) | Use | Coverage |
|---|---|---|
| `data/real_kalshi_combos.jsonl`, rows with `row_type == "leg_grades"` | Graded legs per combo ticket (outcome, `side_ask`, model fields). The latest `graded_at` row per ticket is kept | 598 graded tickets; 202 carry NFL legs; 2,422 NFL ticket-legs, Sep 28 to Dec 26 |
| Same file, placement rows (`placed_at` / `ts_pt`, `payout`) | Placement time against kickoff; payout | Linked by MVE ticker |
| `research/loss_autopsy/legs_all.jsonl` | Coverage check (Dec 1 to 25) | 3 NFL tickets missing from the panel: all Dec 25 cash-outs, each with one non-NFL miss (§3.4) |
| `research/loss_autopsy/dabble_audit.json` | Dabble NFL legs | 15 slips, 112 NFL legs, Oct 29 to Dec 17 |
| `data/_guardian_backfill/2026-12-26/nfl/` (`nfl_games.csv`, `roster_weekly_2026.csv`, `nfl_week_2026.csv`, `play_by_play_2026.csv.gz`) | Game ids, kickoffs, closing lines; position and jersey matching; box results; true `qb_scramble` | 2026 weeks 1 to 16. Week 16 holds the Dec 25 games only, and Dec 26 results are absent |
| `CLA-317_scripts/sctx.json`, `mctx.json` | Expected starter and his strictly prior `sr8` and scramble bucket; defence man-rate z from the previous season's labels | 2021 to 2026 and 2024 to 2026 |
| `CLA-317_scripts/qr_legs.jsonl` | CLA-132 walk-forward QB rushing ladder legs (2026 test season used here) | 4,104 expected-starter rows in 2026 |

**Matching.** Kalshi player codes (`TEAM + initial + SURNAME + jersey`) were matched to `roster_weekly_2026.csv` by team and jersey and checked against the surname. 13 `KXNFLTD` legs did not parse. 11 legs matched a non-QB to a passing market or a QB to a receiving market; these are probably jersey changes and are left out of the QB classes. Kalshi `LAR`/`JAC`/`WSH` map to nflverse `LA`/`JAX`/`WAS`.

**Timing.** Features are as of before kickoff: `sr8` comes from games strictly before the target game (CLA-222 `feat_asof`), and the man z comes from the previous season. The realised-scramble cuts in §4.5 are post-hoc diagnostics and are labelled that way. Kickoff is nflverse `gametime` (Eastern) converted to UTC. `in_game` means `placed_at` is later than kickoff.

**What "2026 true labels" means.** The 2026 play-by-play has 872 rows with `qb_scramble = 1`. 52 of them are `no_play` (about 6%), and those are included in the team scramble counts. Scramble rows carry the quarterback in `passer_id`, with `rusher_id` empty, and §11 p13 checks that attribution. The `sr8` expectations are built from CLA-132's label-free twin (dropbacks − attempts − sacks). True scrambles ran at 0.99 of the twin's expectation overall, so the twin holds up in 2026 [M].

**Sports scope.** NFL only in practice. The ledger has no NCAAF player props; NCAAF legs are moneylines, spreads and totals, and college has no man/zone labels. NBA, NHL and MLB do not apply to this stat. No soccer, tennis or UFC was considered.

---

## 2. The ticket landscape: where losses actually come from [M]

| Month | Tickets with NFL legs (graded complete) | Won at settlement | Mean legs per ticket |
|---|---:|---:|---:|
| Sep 2026 | 2 | 0 | 7.5 |
| Oct 2026 | 35 | 1 | 19.9 |
| Nov 2026 | 78 | 2 | 30.2 |
| Dec 2026 (to Dec 26) | 84 | 0 | 43.5 |

- Misses per ticket: 0 (3 tickets), 1 (7), 2 (11), 3 (18), 4 (20), 5 (22), 6 or more (118).
- All-sport ticket-legs on these tickets: 6,721, of which 1,274 missed.
- NFL ticket-leg misses by market: receiving yards 178, anytime TD 125, spread 77, RB rushing 74, moneyline 58, **QB passing 52**, receptions 37, team total 16, **QB TD 6**, **QB rushing 6**, rush+rec 4, game total 3 (636 in all).

**Reading.** Tickets lose because they are long and carry many legs priced 75–85c, not because of one leg class. A topic rule can raise the hit rate of the legs it touches. It cannot rescue tickets that also miss five other legs. That is why every topic rule in §5 rescues zero tickets.

---

## 3. Failure modes tied to the topic, leg by leg

### 3.1 FM1: QB rushing YES floors bought unprotected, unpriced or in game [M]

All 10 distinct QB rushing legs (16 ticket-legs) in the panel:

| Date | Leg | Side | Ask | Protected | Placed vs kickoff | Result (actual) | Context: own bucket / opponent man z |
|---|---|---|---:|---|---|---|---|
| Dec 17 | Herbert 15+ | YES | none | No | 123 min before | Miss (8) | high (`sr8` 0.093) / SF −0.76 zone-heavy |
| Dec 17 | Purdy 10+ | YES | none | No | 123 min before | Hit (15) | high / LAC −1.20 |
| Dec 17 | Purdy 5+ (2 tickets) | YES | none | No | 81 and 84 min **after** | Hit | high / LAC −1.20 |
| Dec 21 | Mahomes 30+ | NO | 93c | — | 35 min before | Hit (21) | mid / NE +0.05 |
| Dec 21 | Mahomes 15+ (2 tickets) | NO | 72c, 74c | — | 5 min before; 3 min after | Miss, miss (21) | mid / NE +0.05 |
| Dec 21 | DeVito 40+ | NO | 91c | — | 35 min before | Hit (2) | mid / KC +0.72 |
| Dec 21 | DeVito 25+ | NO | 74c | — | 3 min after | Hit (2) | mid / KC +0.72 |
| Dec 25 | Allen 30+ | YES | 84c | No | **107 min after** | Miss (25) | high (0.073) / DEN +1.80, most man-heavy |
| Dec 26 | Richardson 25+ (3 tickets) | YES | 98c–100c | Yes | 47–50 min after | Hit | mid / CIN +0.66 |
| Dec 26 | Daniels 10+ (3 tickets) | YES | none | Yes | 192 and 7 min before; 97 min after | Miss (graded by Kalshi; box not on disk) | top tenth (0.086) / MIN −1.73, most zone-heavy |

**Two-sided reading.**
- *Missed legs:* Allen 30+ is the matchup the idea favours most (top-third scrambler against the most man-heavy defence), and it missed. It was also in game, unprotected and below an 85c floor, so the standing rules alone remove it. Daniels 10+ is the reverse case: a top-tenth scrambler against the most zone-heavy defence. A believer in the idea would have shaded it down, and it missed. One leg each way cannot separate the hypotheses, and §4 does that with 427 team-games instead.
- *Passed winners:* the only hits on YES floors are Purdy (unpriced, two of three in game) and Richardson (in game at 98c+, when the outcome was nearly known). None is a pregame, priced, Protected 85c+ leg, so the standing rules cost no winning pregame leg in this class.
- *Fix:* none new. Standing rules S1 (`*PROT` on every YES player prop), the 85c floor and the in-game ban already cover every miss. **Audit gap found:** the Dec 26 Daniels legs were bought on three tickets with no recorded ask (two untracked fills and one manual ticket). The probability floor cannot be checked after the fact on such tickets.

### 3.2 FM2: QB rushing NO ceilings at low rungs [M]

- Panel: 4 distinct priced ceilings, all from Dec 21 KC@NE and NYG@KC. Mahomes 15+ NO at 72–74c missed on 2 tickets (21 yards; 3 scrambles for 21 of them). Every rung under 50 was placed between 5 minutes before and 3 minutes after kickoff, or at 72–74c.
- **Mechanism [M]:** in 2026, starter games (15+ attempts, n = 459) went over 15/20/25/30/40/50 yards 40.5/31.4/24.2/16.1/10.0/5.9% of the time. The share of those overs that designed-run yards alone would not have reached was 90.3/93.1/95.5/93.2/95.7/100%. A QB rushing ceiling therefore loses on scramble yardage, which is the stat in this brief.
- **Is that variance predictable from coverage?** Raw over-rates are higher against man-heavy defences at every rung (25+: 28.0% against 22.5% zone-heavy, z 1.15; 50+: 8.3% against 5.2%, z 1.12). For high scramblers, 25+ ran 53.3% against man-heavy and 32.2% against zone-heavy (z 2.2, 45 and 59 games). The CLA-132 ladder already conditions on the quarterback's own rate, and against the ladder the man effect disappears in 2026: ceilings rated 90%+ hit 92.5% against 92.7% rated when facing man-heavy defences, and 93.0% against 92.5% facing zone-heavy ones (107 and 114 legs). The raw gap reflects *which* quarterbacks face man-heavy defences, not a coverage effect.
- *Two-sided counterfactual on the ladder board (2026 test season, expected starters):* a "no ceiling against man-heavy defences" veto (CLA-317 V3(b)) would remove 107 ceilings rated 90%+ that hit 92.5%: about 99 winners to avoid 8 misses, with no calibration gain. That veto fails forward.
- *Fix:* keep CLA-317 V3(a) (no QB rushing NO ceiling under the 50 rung) as a shadow flag. Its basis is the ladder over-rating low rungs (CLA-317: 89.6% against 92.5%, z −3.44) [C], not coverage. Drop V3(b).

### 3.3 FM3: QB passing YES floors [M]

Distinct legs where the quarterback is the passer (113 distinct, 196 ticket-legs). Priced pregame YES floors hit 69.2% against an 83.8% ask (26 legs, 16 games, z −1.44). Priced pregame NO ceilings hit 90.9% against 88.4% (33 legs).

| Own expected starter's scramble bucket | YES floors, priced | Hit | Ask | Diff |
|---|---:|---:|---:|---:|
| Low | 15 | 80.0% | 83.5% | −3.5 |
| Mid | 11 | 45.5% | 85.7% | −40.2 (Mahomes Dec 21: 3 legs, one game) |
| High | 7 | 100% | 87.9% | +12.1 |

| Opponent man tercile | YES floors, priced | Hit | Ask |
|---|---:|---:|---:|
| Zone-heavy | 12 | 66.7% | 83.6% |
| Middle | 13 | 69.2% | 83.7% |
| Man-heavy | 8 | 87.5% | 89.9% |

- The theory says a high scrambler facing man coverage turns throws into runs and loses passing yards. The data show the opposite sign (high scramblers 7 of 7; man-heavy 7 of 8). Nothing here supports a scramble-based haircut on passing floors.
- What separates the hits from the misses is price and timing. Under the shadow lint (§8), passing legs with no flag hit 87.5% against an 88.8% ask (48 distinct priced legs, z −0.22), which is calibrated. Flagged passing legs (unpriced, under 85c, in game, or a second leg in the same QB cluster) hit 68.0% against 82.9% (25 priced, z −0.99) and 60.2% over all 108 flagged ticket-legs.
- *Near misses:* Y7QVJPQEZ (Dec 25, 14 NFL legs, 2 misses) lost on Stafford 1+ passing TD `*PROT` YES and Darnold 175+ passing yards `*PROT` YES (173 yards, with no ask recorded on either). Darnold scrambled once. These are price and audit failures, not scramble failures.

### 3.4 FM4: one quarterback's passing cluster on one ticket [M]

Definition (T1): a ticket that holds, for one team-game, a QB passing YES leg and at least one more YES leg from {that QB's passing legs, his team's receiving floors}. The highest-ask leg is kept and the rest are flagged.

| | Distinct priced legs | Games | Hit | Ask | Diff (pp) | Game-clustered z | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1 extra legs | 50 | 10 | 62.0% | 84.8% | −22.8 | −2.15 | 0.271 |
| Receiving floors with no flag | 353 | 56 | 83.6% | 83.7% | −0.2 | −0.07 | 0.124 |

- T1 touched 47 tickets (203 graded ticket-legs, 66 misses). Biggest single bust: Dec 21 KC@NE, where Mahomes threw for 109 yards and missed 150+ (92c), 175+ and 200+ (70c), and 1+ passing TD (85c) on the same tickets.
- This is the pre-registered direction from CLA-312 and CLA-313 (QB-to-receiver dependence 0.14 [C]), so it is closer to a confirmation than a data-mined cell. At z −2.15 it is still below the promotion bar, and 10 games is a small cluster count.
- *Passed winners:* 31 of the 50 flagged legs hit. T1 does not remove them: it moves them to a different team-game, and the builder refills the slot from the next-ranked leg with a different quarterback (switch player; never tighten a rung).
- *Ticket rescue:* zero. Every T1-touched losing ticket had misses outside the cluster.

### 3.5 FM5: receiver floors behind scramblers (CLA-317 lead) [M]

| Own bucket | Priced receiving YES floors | Hit | Ask | Diff |
|---|---:|---:|---:|---:|
| Low | 52 | 80.8% | 82.1% | −1.3 |
| Mid | 59 | 59.3% | 80.2% | −20.9 (z −1.62; concentrated in a few games) |
| High | 50 | 82.0% | 81.3% | +0.7 |
| High, ask 90c+ | 8 | 87.5% | 94.3% | −6.8 (7 of 8) |

- CLA-317's lead (90%+ receiver floors behind top-third scramblers, −6.1 pp in 2025–26 on ladder legs [C]) does not show on placed legs at any ask band, so it stays a logged lead with no rule.
- High scrambler against a man-heavy defence (the stat's own trigger): 14 receiving floors, 85.7% against 84.5%. Rule R3 (drop them) would remove 59 hitting ticket-legs to avoid 6 misses.
- Post-hoc only: receiving floors hit 81.6% when their quarterback scrambled 0–1 times, 64.8% at 2–3 and 66.7% at 4+ (76/54/12 legs). The direction matches the idea that broken plays steal targets. It is not usable before kickoff because the pregame signals (`sr8`, man z) do not predict realised scrambles beyond the quarterback's own rate (§4).

### 3.6 FM6: QB touchdown legs and Dabble QB rushing-TD Less [M]

- Kalshi anytime-TD NO on quarterbacks: high scramblers 8 of 8 (ask 0.80), mid 6 of 8, low 3 of 4. Misses: Richardson (13 carries), Mendoza (4 scrambles), and Winston (0 attempts, 2 carries: a gadget or short-yardage role). Anytime-TD NO legs across all positions under-hit (77.4% against 83.1%, 155 legs, z −2.35), but that is a TD-market issue (TEs 72.9% against 83.4%), not a scramble one.
- Dabble: six QB rushing-TD Less 0.5 legs on the Nov 1 `td_safe` slip hit 5 of 6 at model 0.886–0.938. The miss was Prescott (mid scrambler, 4 scrambles, 1 rushing TD). The Nov 15 Bryce Young leg hit. With 7 legs there is nothing to change.

### 3.7 FM7: team and game legs with a high-scramble quarterback [M, lead]

- Spreads, moneylines and team totals taken on a team whose expected starter is a high scrambler hit 94.4% against a 71.6% ask (18 legs, 12 games, z 1.92). This is a positive lead, one of about 170 cells, and it is not significant after correction.
- Game totals: 19 distinct priced legs in total (NO 7 of 7). CLA-317's booster lead (two top-third scramblers finish within 14 of the closing total more often [C]) cannot be tested at this count.

### 3.8 FM8: audit and ledger failures found during the review [M]

1. **In-game placements hidden as "date only".** CLA-317 could not time the Dec 25 rows. The placement rows in `real_kalshi_combos.jsonl` do carry `placed_at`, and Allen 30+ (D25W3_1000) was placed 107 minutes after kickoff. Across the panel, 174 QB/receiver/RB/TD ticket-legs were placed in game; they hit 76.3% against 82.3% (93 distinct priced legs, z −0.72).
2. **Cash-outs reported as winners.** MZNGRATHN and E2I2NMAUR (Dec 25) appear as "won" in CLA-317 §3.7 and in `legs_all.jsonl` (`ticket_won` true). At settlement each missed Derrick Jones Jr. 3+ steals NO (44 of 45 legs), and the dollars came from cash-outs at 8:50 and 8:55 PM PT. This matches the known `legs_all` trap [C].
3. **Unpriced legs on live tickets.** 74 of the 198 QB-passing ticket-legs and every Dec 26 Daniels rushing leg have no `side_ask`. Untracked fills (`untracked_*`, `U_*`) and manual tickets skip the pre-bet snapshot, so the probability floor cannot be audited.
4. **Dabble length.** One historical Dabble slip (`2026-10-29_slip2`, reported real) had 20 legs and went 7 for 20. All later slips have 16. The standing order is exactly 16, and the post-mortem pipeline should flag any other length (§8).

---

## 4. Forward test of the mechanism with true 2026 labels [M]

Target: realised scrambles minus expected scrambles (`sr8` × realised dropbacks) per team-game, 2026 weeks 1–16, expected starters with an `sr8`, 15+ dropbacks, opponent man z from 2025 labels. n = 427.

| Group | Opponent | Team-games | Scrambles/game | Expected/game | Ratio | Diff/game (SE) |
|---|---|---:|---:|---:|---:|---:|
| All | Zone-heavy | 162 | 1.89 | 1.91 | 0.990 | −0.02 (0.13) |
| All | Middle | 123 | 1.69 | 1.91 | 0.886 | −0.22 (0.14) |
| All | Man-heavy | 142 | 2.04 | 1.95 | 1.043 | +0.08 (0.12) |
| High scramblers | Zone-heavy | 66 | 2.71 | 2.77 | 0.981 | −0.05 (0.26) |
| High scramblers | Man-heavy | 51 | 2.76 | 2.79 | 0.992 | −0.02 (0.24) |
| Low+mid | Zone-heavy | 96 | 1.32 | 1.32 | 1.003 | 0.00 (0.13) |
| Low+mid | Man-heavy | 91 | 1.63 | 1.48 | 1.097 | +0.14 (0.13) |

OLS with HC0 errors, `(scr − exp) ~ 1 + man_z + sr8c + man_z × sr8c` (`sr8c` = (`sr8` − 0.05) × 100): man_z +0.045 (SE 0.072, z 0.62); `sr8c` −0.027 (z −0.75); interaction −0.012 (SE 0.034, z −0.35). The correlation of realised with expected scrambles is 0.43.

**Verdict.** This is the stat's first season scored with true labels and a fixed prior-season man rate. It repeats CLA-317's null [C]: man coverage adds at most a tenth of a scramble a game, and nothing extra for high scramblers. The idea's specific claim (high scrambler × man → more scrambles) has the wrong sign in 2026 (−0.02 a game). `p_shift` stays at 0.0.

---

## 5. Ticket-level two-sided counterfactuals [M]

199 graded tickets. *Rescuable* means a ticket lost and every one of its misses was a flagged leg. *Winners touched* means a winning ticket held a flagged leg. Expected gains use a replacement leg at 90% per flagged leg.

| Rule | Tickets flagged | Flagged ticket-legs (hit / miss) | Mean ask | Rescuable tickets | Winners touched | Verdict |
|---|---:|---|---:|---:|---:|---|
| R1 QB rushing YES not `*PROT` or in game (standing S1 + in-game ban) | 7 | 6 / 2 | 0.99 (3 priced) | 0 | 0 | Standing; keep |
| R2 QB rushing NO ceiling under 50 (CLA-317 V3(a)) | 3 | 3 / 2 | 0.81 | 0 | 0 (2 cash-out tickets in §3.8 would be touched) | Shadow |
| R3 Topic: receiving YES, high scrambler vs man-heavy | 20 | 59 / 6 | 0.85 | 0 | 0 | Reject |
| R4 Topic: QB passing YES, high scrambler vs man-heavy | 10 | 9 / 1 | 0.93 | 0 | 0 | Reject |
| R5 CLA-317 lead: receiving YES at 90c+, high scrambler | 17 | 18 / 9 | 0.93 | 0 | 0 | Lead only (7 of 8 distinct) |
| R6 Any NFL player leg in game (standing S17) | 30 | 169 / 75 | 0.83 | 2 (needs 8 and 11 replacements; expected 0.74 tickets, about $279 of payout) | 0 | Standing; enforce |
| R7 = T1 QB passing cluster, extra legs | 47 | 137 / 66 | 0.85 | 0 | 0 | **Paper-test** |
| R8 QB passing YES under 85c | 19 | 13 / 6 | 0.76 | 0 | 0 | Covered by the floor; part of F3 |

**What would have raised hit rates.** No rule moves a ticket from loss to win, because the losses are spread across 6+ legs per ticket (§2). Measured per leg, the gains come from T1 (−22.8 pp legs removed), the in-game ban (−5.9 pp) and the QB-passing price gate. The stat itself (R3, R4) removes more winners than losers.

**Dollar framing.** Over this period the topic rules would have saved $0 of settled losses and cost $0 of settled winners: none of the 3 settlement winners held a flagged leg. The only rule with rescuable tickets is the standing in-game ban (two Nov 29 tickets of $750 and $101.62 payout, each needing 8–11 replacement legs, so the expected value is small).

---

## 6. Board-side counterfactuals (passed winners) from the ladder [M]

The NFL QB-rushing board was never logged as candidates, so `research/loss_autopsy/counterfactuals_all.jsonl` has no NFL passed winners (all 16,928 are NBA, NCAAB or NHL). The CLA-132 walk-forward ladder for the 2026 test season stands in for the board.

| Leg type | Rating band | Opponent | Legs | Hit | Ladder | Diff (pp) |
|---|---|---|---:|---:|---:|---:|
| NO ceiling | 90%+ | Zone-heavy / Middle / Man-heavy | 114 / 83 / 107 | 93.0 / 94.0 / 92.5% | 92.5 / 92.2 / 92.7% | +0.5 / +1.7 / −0.2 |
| NO ceiling | 85%+ | Zone / Middle / Man | 126 / 95 / 115 | 90.5 / 89.5 / 89.6% | 88.0 / 88.2 / 88.3% | +2.4 / +1.3 / +1.3 |
| YES floor | 80%+ | Zone / Middle / Man | 25 / 17 / 24 | 60.0 / 64.7 / 87.5% | 82.8 / 83.1 / 83.0% | −22.8 / −18.4 / +4.5 |
| YES floor | 85%+ | Zone / Middle / Man | 12 / 7 / 11 | 83.3 / 71.4 / 81.8% | 87.9 / 88.1 / 86.4% | −4.5 / −16.6 / −4.6 |

- *Passed winners the idea would have added* (man-heavy YES floors): at 85%+ these are 11 legs hitting 81.8% against 86.4%, so adding them would not beat their rating. At 80%+, man-heavy floors look better than zone-heavy (87.5% against 60.0%, z 2.3, 24 and 25 legs). That is one of the roughly 170 cells in this brief and it does not appear at 85%+. It stays a logged lead.
- *Winners a man-heavy veto would have removed:* see §3.2 (107 ceilings, 92.5% hit).
- Only 3 floors were rated 90%+ in all of 2026, and CLA-317's Week 16 board had no QB rushing YES mid at 85c+ [C]. The leg class the idea targets hardly exists at Blaine's floors.

---

## 7. Fixes, ranked by expected effect on winning each leg

| # | Fix | Leg class | Evidence | Status |
|---|---|---|---|---|
| 1 | **T1:** at most one YES leg per QB passing cluster (QB passing legs + his receivers, same team-game); refill from a different team-game | QB passing, receiver floors | −22.8 pp, z −2.15, 50 legs, 10 games; prior direction from CLA-312/313 | Paper-test |
| 2 | **F3:** QB passing YES only when priced 85c+ before kickoff (Blaine's floor if higher) | QB passing | Unflagged 87.5% vs 88.8% (calibrated); flagged 68.0% vs 82.9% | Mostly standing floor; paper-test the explicit gate |
| 3 | Enforce the in-game ban using `placed_at` against kickoff, not the slate date | All player legs | 76.3% vs 82.3%; Allen 30+ | Standing (S17); fix the audit |
| 4 | Block any live leg without a recorded side ask; reconcile untracked fills before grading | All | 74 unpriced QB-passing ticket-legs; Daniels 10+ ×3 | Audit fix |
| 5 | QB rushing YES only on a priced `*PROT` market at the requested floor, rated by the tight mid | QB rushing | All misses in §3.1 fail this | Standing |
| 6 | QB rushing NO ceiling only at 50+ (V3(a)) | QB rushing | Ladder over-rates low rungs [C]; 90–100% of busts are scramble-driven | Shadow |
| 7 | Grade cash-outs and settlements separately in every post-mortem | Auditing | §3.8 item 2 | Audit fix |
| 8 | No scramble × man shift, veto or bonus | All | §4 null; R3/R4 remove winners | Reject |

Unchanged standing rules: Protected Picks on every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; when a safer ceiling rung is at its exposure cap, switch to a different player rather than a tighter rung; no NCAAB legs on live tickets; stakes in dollars.

---

## 8. Specification

### 8.1 Feature definitions (all known before kickoff)

| Field | Definition | Source |
|---|---|---|
| `own_sr8` | Expected starter's scrambles ÷ dropbacks over his last 8 qualifying games, shrunk with 5 in 100 (label-free twin) | `CLA-317_scripts/sctx.json` [C] |
| `own_scramble_bucket` | Thirds of `sr8` using earlier-season cuts (2026: low < 0.0389, high ≥ 0.0571; top tenth ≥ 0.0802) | Same |
| `opp_man_z_prev` | Opposing defence's man share of labelled 2025 pass plays, standardised across the 32 defences | `CLA-317_scripts/mctx.json` `prev["2026|DEF"]` |
| `opp_man_tercile` | man if z ≥ +0.43, zone if z ≤ −0.43, else mid (fixed in advance) | — |
| `leg_class` | QB_RUSH (rushing yards, QB), QB_PASS (passing yards/TDs/completions/INTs, QB), QB_TD, RECV (receptions/receiving yards, WR/TE/RB) | Kalshi series + roster position |
| `qb_cluster` | (game_id, team) for QB_PASS and RECV YES legs | — |
| `in_game` | `placed_at` (UTC) later than nflverse kickoff (Eastern → UTC) | Placement row, `nfl_games.csv` |
| `p_shift` | Always 0.0 for this stat | §4 |

### 8.2 Flags

| Code | Condition | Action proposed |
|---|---|---|
| F0_IN_GAME | `in_game` true on any player leg | Block (standing) |
| F1_QBRUSH_YES_NOT_PROT | QB_RUSH YES and series lacks `PROT` | Block (standing) |
| F1b_NO_PRICE | QB_RUSH YES with no side ask | Block (audit) |
| F1c_BELOW_FLOOR | QB_RUSH YES ask below the requested floor (default 0.85) | Block (standing) |
| F2_QBRUSH_NO_UNDER_50 | QB_RUSH NO with rung < 50 | Shadow flag |
| F3_QBPASS_YES_BELOW_85_OR_UNPRICED | QB_PASS YES with ask missing or < 0.85 | Paper-test as a block |
| T1_QB_CLUSTER_EXTRA_LEG | Second or later YES leg in a `qb_cluster` that contains a QB_PASS leg (keep the highest ask) | Paper-test as a block; refill with a different team-game |
| T2_SECOND_RUSH_LEG_SAME_QB | Second QB_RUSH leg on the same QB | Block (CLA-317 E1) |
| D16 | Dabble slip with `n_legs != 16` | Block (standing) |

### 8.3 Pseudocode (implemented in `CLA-411_scripts/cla411_shadow_lint.py`, executed over the panel)

```python
def lint_ticket(legs, p_floor=0.85):
    out = []
    clusters = defaultdict(list)
    for i, leg in enumerate(legs):
        c = leg_class(leg)
        f = []
        if leg.in_game: f.append("F0_IN_GAME")
        if c == "QB_RUSH" and leg.side == "yes":
            if not leg.series.endswith("PROT"): f.append("F1_QBRUSH_YES_NOT_PROT")
            if leg.ask is None: f.append("F1b_NO_PRICE")
            elif leg.ask < p_floor: f.append("F1c_BELOW_FLOOR")
        if c == "QB_RUSH" and leg.side == "no" and leg.rung < 50: f.append("F2_QBRUSH_NO_UNDER_50")
        if c == "QB_PASS" and leg.side == "yes" and (leg.ask is None or leg.ask < 0.85): f.append("F3_QBPASS_YES_BELOW_85_OR_UNPRICED")
        if leg.side == "yes" and c in ("QB_PASS", "RECV"): clusters[(leg.game_id, leg.team)].append(i)
        out.append(f)
    for idx in clusters.values():
        if len(idx) > 1 and any(leg_class(legs[i]) == "QB_PASS" for i in idx):
            keep = max(idx, key=lambda i: legs[i].ask or 0)
            for i in idx:
                if i != keep: out[i].append("T1_QB_CLUSTER_EXTRA_LEG")
    return out   # p_shift is 0.0 for every leg; flags never change a probability
```

Replacement rule for any block: take the next-ranked candidate from a different team-game whose tight mid clears Blaine's floor. Never lower the floor and never move to a tighter rung on the same player. If nothing clears, build the Kalshi ticket one leg shorter. A Dabble slip is refilled to exactly 16 legs or not issued.

### 8.4 Shadow-output schema `cla411.qb_scramble_postmortem.v1` (one row per QB-linked leg per ticket)

```json
{"schema": "cla411.qb_scramble_postmortem.v1", "ticket": "KXMVE...", "tag": "D25W3_1000", "slate_date": "2026-12-25",
 "game_id": "2026_16_BUF_DEN", "market_ticker": "KXNFLRSHYDS-26DEC25BUFDEN-...-30", "side": "yes", "leg_class": "QB_RUSH",
 "player": "Josh Allen", "team": "BUF", "opp": "DEN", "line": 30.0, "ask": 0.84, "prot": false, "in_game": true,
 "mins_before_ko": -107, "own_qb": "Josh Allen", "own_sr8": 0.073, "own_scramble_bucket": "high", "own_top10": 0,
 "opp_man_z_prev": 1.80, "opp_man_tercile": "man", "p_shift": 0.0,
 "leg_flags": ["F0_IN_GAME", "F1_QBRUSH_YES_NOT_PROT", "F1c_BELOW_FLOOR"], "ticket_flags": [], "verdict": "FLAG",
 "outcome": "miss", "realised_qb_scrambles": 3}
```

`outcome` and `realised_qb_scrambles` are filled at grading, never at build time. The replay output over the panel is `CLA-411_scripts/shadow_cla411.jsonl` (1,290 rows: 873 PASS, 417 FLAG).

---

## 9. Promotion criteria

Nothing moves into live parlays, Dabble slips or model code until Blaine has seen it and said yes.

| Candidate | Paper test | Promotion bar | Expected time to decide |
|---|---|---|---|
| T1 QB cluster | Score every QB_PASS/RECV YES leg built from Dec 28 onward, flagged or not; compare flagged extra legs with unflagged legs at the same ask band, clustered by game | Forward t ≥ 3.0 on hit minus ask; Brier of flagged legs worse than unflagged by ≥ 0.03; at least 20 games | The NFL season has about 3 weeks left, so likely only after NFL playoffs or next season. A ticket-construction rule may be adopted earlier only by Blaine's explicit decision, since it costs nothing when legs are refilled from other games |
| F3 QB passing price gate | Same, on QB_PASS YES | Forward t ≥ 3.0 | Same |
| F2 ceiling under 50 | Ladder plus any priced board captures | Forward t ≥ 3.0 against tight mids, not against the ladder | Next season |
| Scramble × man shift | — | Closed: four briefs, no effect | — |

Each tested version goes into the multiple-testing ledger. The Dec 27+ holdout stays sealed.

**Multiple-testing count for this brief.** About 170 cells: 72 leg cells in p06, 8 ticket rules in p07, 51 decomposition and ladder cells in p11, 18 flag cells in p16, and about 20 others. The Bonferroni bar for 170 two-sided tests at 5% is |z| ≥ 3.6. Nothing clears it. The strongest results are T1 (z −2.15, a prior-directed test), the 80%+ man-heavy floor cell (z 2.3) and the high-scrambler 25+ raw cell (z 2.2). Add these to the ledger beside CLA-132 (138 Freebuff tests plus ladder arms), CLA-222 and CLA-317 (about 630 cells).

---

## 10. Limitations and unverified items

- The QB-linked placed sample is small: 10 distinct QB rushing legs, 113 QB passing legs, 22 QB TD legs. Every placed-leg cell is noisy, and CLA-317's ladder panels remain the larger evidence base.
- The panel covers only tickets with a `leg_grades` row. 3 Dec 25 tickets missing from it were checked by hand (§1). Tickets graded only through other row types before December could be missing too, and I did not audit that.
- Asks are missing for 30–50% of the NFL legs in some classes (untracked fills, manual tickets and early-season placements). Priced-only cells may be biased toward the tracked pipeline.
- Dec 26 legs are graded by Kalshi, but the Dec 26 box scores and play-by-play are not on disk, so `actual` and realised scrambles are empty for them.
- The 2026 man rate is not measured: 2025 labels stand in for it (year-to-year r about 0.47 [C]). A real 2026 in-season label would be a better test, and the participation file returned 404 [C].
- The kickoff conversion assumes US Eastern standard time for November–December and daylight time for September–October. Christmas kickoffs were checked by hand.
- 11 legs had position mismatches from jersey matching and were left out of the QB classes.
- Payouts come from the first placement row per ticket. Where a ticket had several fills, the payout may be understated.
- The F3 and T1 cells were measured on data that informed them: T1's direction was set by CLA-312/313, but F3 was chosen after seeing QB passing YES under-hit. Treat F3 as in-sample.

---

## 11. Files and programs (all under `research/claude_architect/reports/CLA-411_scripts/`)

| File | Purpose | Output |
|---|---|---|
| `p01_inventory.py` | NFL/NCAAF passed winners and graded legs in the ledgers | printed |
| `p02_cols.py` | 2026 NFL file columns and play-by-play week coverage | printed |
| `p03_rowshape.py` | Shapes of combo rows that carry NFL legs | printed |
| `p04_build_legs.py` | Tagged NFL ticket-leg panel; 2026 team-game true-scramble table; date guard < 2026-12-27 | `nfl_legs.jsonl` (2,422 rows), `team_game.jsonl` (456) |
| `p05_dabble_nfl.py` | Dabble NFL legs | `dabble_nfl_legs.jsonl` (112) |
| `p06_analysis.py` | Class, bucket, man-tercile and realised-scramble cells with game-clustered z; QB passing listing; §4 forward test and OLS | `res_cells.json`, `tg2026_scr_vs_man.json` |
| `p07_ticket_cf.py` | §5 ticket counterfactuals; TD breakdown | `res_ticket_cf.json` |
| `p08_near_miss.py` | Every missed leg on 0–2-miss tickets | `res_near_miss.json` |
| `p09_check_dec25.py` | Settlement status of the two Dec 25 cash-outs | printed |
| `p10_coverage_gap.py` | `legs_all.jsonl` NFL tickets absent from the panel | printed |
| `p11_rush_decomp.py` | Scramble vs designed rushing yards by rung; 2026 ladder by man tercile; Dabble QB legs | `qb_rush_decomp_2026.json` |
| `p12_scramble_flag_check.py`, `p13_scramble_flag_check2.py` | Check of scramble attribution (`passer_id` on scramble rows) | printed |
| `p14_summary.py` | §2 counts and two z checks | printed |
| `cla411_shadow_lint.py` | §8 lint prototype, executed: `python3 cla411_shadow_lint.py nfl_legs.jsonl shadow_cla411.jsonl` | `shadow_cla411.jsonl` (1,290) |
| `p15_shadow_summary.py`, `p16_flag_cluster_z.py` | Hit rates and game-clustered z by flag | printed |

All programs read only the files in §1 and write only into this folder. Run them from any directory with `python3 <path>`, in the order p04 → p05 → p06/p07/p08/p11 → lint → p15/p16.
