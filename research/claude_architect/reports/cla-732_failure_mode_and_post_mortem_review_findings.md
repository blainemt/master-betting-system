# CLA-732 — Failure-Mode and Post-Mortem Review: Findings (pass 2)

Worker 4, December 28, 2026, 8:33–8:50 AM PT. Research only: no bets, no RFQs, no production edits, no daemons touched, no git commands, and no SQLite, `-wal`/`-shm`, parquet file or protected app opened. Results for games on December 27 or later were not read; every ticket and leg here has a slate date of December 26 or earlier.

**Which "Findings" this is.** Two different "Findings" headings exist in the repo. Pass 1 (CLA-456) reviewed the GB-145 §3 RFQ claims in `research/discovery/all_sport_booster_universe.md`. This brief names `research/discovery/2026-12-26_discovery.md`, whose "Findings" are seven external results: (1) a base-rate prior shift beats Platt and isotonic, (2) volume weighting reverses favourite-longshot (FLB) calibration signals in thin contracts, (3) choose specifications against the estimand, not the fit, (4) markets beat models on sorting rather than calibration, (5) conformal risk-control tooling (Learn-then-Test), (6) hobby repos are low signal, and (7) teams priced at 80%+ won about as priced. CLA-682 already tested 1–4 and 7 at leg level with walk-forward Brier. This pass does what CLA-682 did not: it turns each finding into a **ticket-level, two-sided post-mortem** on settled placed tickets. For each rule it counts the losers it would have rescued and the winners it would have cost, and it compares observed kills with an ask-implied expectation and an ask-matched placebo. It also adds **new data**: 71 tickets from December 25–26 that none of the CLA-456, CLA-488 or CLA-715 panels contained.

---

## 1. Summary for Blaine

1. **The ledger overstates wins: 6 recorded, only 2 held to settlement.** `research/loss_autopsy/legs_all.jsonl` marks 6 tickets as won in December 1–26. Four of them were closed mid-game (cashed out). Held to settlement, only 2 tickets won: a 6-leg on December 1 and a 10-leg on December 26, and the 10-leg was itself cashed out $0.80 below its held payout. Against the ask product, 8.56 held wins were expected on the 252 fully priced tickets (Poisson P(≤2) ≈ 0.009).
2. **The largest P&L event in the window was three Dec 25 cash-outs on one losing leg.** At 8:50–8:55 PM PT on December 25, three 45- and 50-leg tickets were sold for +$364.27, +$97.25 and +$69.28 net (**+$530.80**). Held, all three would have lost. The only miss on each was the same reused **player NO ceiling**: Derrick Jones Jr. NO on 3+ steals, ask 90c; he finished with exactly 3. The same player's 8+ rebounds NO (85c) killed two more 35-leg tickets. That breaks two standing orders at once: no player NO ceiling traps, and vary players across tickets.
3. **Finding 1 (prior shift) adds nothing beyond the current hand rules.** A walk-forward class-level logit shift, with no future outcomes used, gives a Brier score of 0.1134 against 0.1130 for the raw ask on 5,019 unique test legs, and 0.0748 against 0.0747 at 90c+. On its own the shift-flag drop looks strong (16 kills observed vs 11.5 expected, z 3.24), because it learns the `*PROT` YES under-96c class. Applied after the hand rules it is null: 1 kill vs 0.32 expected on 9 tickets, against a placebo of 1 vs 1.15.
4. **Finding 5 (multiplicity-controlled risk control) finds the right class, but too late to matter.** A trailing binomial block with Bonferroni over classes (α 0.10/K) fired once: NFL `*PROT` YES under 90c on December 26 (35 legs, 68.6% hit vs 85.3% ask). Without multiplicity control (α 0.05) it first flagged NBA `*PROT` YES 90–96c on December 22. By then the hand rule already covered that class, and after the hand rules the block is null (0 kills vs 0.25 expected).
5. **Finding 2 (weighting flips the sign) holds in our book: our losses are exposure-weighted, not count-weighted.** Over 5,075 unique priced placed legs the leg-count gap to the ask is **−0.80 pp**. Weighted by ticket copies (9,834) it is **−1.83 pp**, and weighted by stake **−2.30 pp**. Three classes that look calibrated or better by leg count turn negative by exposure: NBA standard YES 80–90c (+0.58 → −4.31 pp by copy), NBA player NO 80–90c (+1.72 → −3.11 pp by stake) and NCAAB player NO 90–96c (+0.40 → −2.93 pp by copy). The legs we reuse most are the ones that miss.
6. **Finding 4 (sorting, not calibration) holds inside tickets, and model edge sorts the wrong way.** Within losing tickets, the probability that a missed leg had a lower ask than a hit leg (within-ticket AUC) is 0.596 for the ask, 0.605 for the mid, 0.598 for the model and 0.589 for the shifted ask. For **model minus ask** it is **0.444**: misses had *higher* model edge than the legs that hit. Rescaling does not improve sorting, and quote EV is anti-predictive. This matches the standing priority of true hit probability over quote EV.
7. **Finding 7 (80%+ favourites calibrated) fails on our placed NBA game-line YES legs, but on one slate.** 233 of the 234 unique legs come from December 23. They hit 86.7% against a 90.4% ask (−3.6 pp), so this cannot be generalised. Line NO legs at 80c+ hit 90.2% vs 91.1% (450 legs).
8. **Forward check on unseen data (Dec 25–26): the existing hand rule holds.** `*PROT` YES under 96c: 259 unique legs hit **83.4% vs 88.4% ask (−5.0 pp)**. `*PROT` YES 96c+: **56/56** (ask 97.9%). Kill test: 20 kills vs 16.1 expected (z 2.75). Player NO legs as a class *beat* their asks (90.9% vs 86.7%, 309 legs), so the Dec 25 losses came from reuse concentration, not from the class.
9. **Fixes, ranked by rescued tickets beyond the current rules:** (a) a hard per-leg reuse cap plus a "no player NO ceiling" lint, enforced before RFQ; this would have cut the Dec 25 loss cluster in which two legs killed 10 tickets; (b) the existing `*PROT` YES ≥96c floor (already a standing order) was confirmed forward; (c) a ledger fix so that cash-outs are recorded as `cash_out`, not wins; (d) an automated LTT class monitor (shadow only) as a backstop for new bad classes. Prior shift, width veto and a blanket player-NO drop are **not** recommended. All of this stays in shadow until Blaine says yes.

---

## 2. Data and leakage controls

| Source | Use | Rows |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` (file updated Dec 28, 8:21 AM PT) | graded placed ticket-legs, `slate_date ≤ 2026-12-26`, result in {hit, miss} | 10,202 ticket-legs, 265 tickets, 5,323 unique legs |
| `research/claude_architect/reports/CLA-715_scripts/placed_paths.jsonl` | forward-tracker quotes per placed leg (ask, bid, model p, tip) | 16,293 quote rows |
| `research/claude_architect/reports/CLA-206_scripts/tl2.jsonl` | ticket placement timestamp (fallback when a leg's `placed` field is null) and stake | 561 tickets |
| `data/real_kalshi_combos.jsonl` (`close`, `missed_legs_final_regrade` rows for 5 named tickets only) | cash-out audit | 13 rows |

- **As-of quotes.** For each ticket-leg, I used the last tracker quote at or before the placement second (`t ≤ pt`). This works for 3,873 of 7,549 legs through December 23. For December 25–26 the ledger's `placed` field is null or date-only, so placement time came from the ticket timestamp in `tl2`, and only 231 of 2,653 legs have a quote. Width and mid tests therefore rest almost entirely on December 1–23.
- **Walk-forward.** Every trailing statistic for a leg on slate date D uses only unique legs with slate date before D. December 1 is the first training day and is not scored, which leaves 16 test dates and 5,019 unique test legs.
- **De-duplication.** Leg-level tests use unique legs (`group_by(.l) | first by placement time`), following the CLA-715 copy-inflation trap. Ticket tests use every copy, because tickets are what pay.
- **Held vs realised.** "Win" below means **every graded leg hit**, so a ticket counts as won only if it would have won when held to settlement. Cash-outs are reported separately (§3).
- **Tooling.** The runner refuses `python3`, so every number came from single-line inline `jq`. The Python in §9 is a specification and has not been executed.
- **Class caveat.** The leg type comes from the ledger's `player` field. A handful of NCAAF game and spread legs carry a non-null `player` and are typed as props. That affects fewer than 20 legs and none of the headline cells.

Class key used throughout: `sport | type | band`. Type is `pyP` (`*PROT` player YES), `pyS` (standard player YES), `pn` (player NO), `ly` (game-line YES) or `ln` (game-line NO). Band is `b80` (ask below 0.90), `b90` (0.90–0.96) or `b96` (0.96 and up).

---

## 3. Ticket ledger and the cash-out trap

| Window | Tickets | Fully priced | Held wins | Expected wins (ask product, priced) |
|---|---|---|---|---|
| Dec 1–23 | 194 | 188 | 1 | 5.55 |
| Dec 25–26 (new) | 71 | 64 | 1 | 3.01 |
| **All** | **265** | **252** | **2** | **8.56** |

Miss counts on losing tickets: 1 miss: 24, 2 misses: 25, 3 misses: 22, 4+ misses: 192.

**Ledger vs settlement.** `ticket_won = true` appears on 6 tickets. The `close` and `missed_legs_final_regrade` rows show:

| Ticket | Slate | Legs | Closed | Net realised | Held outcome | Miss |
|---|---|---|---|---|---|---|
| RQD2NTSH63EXVLES | Dec 25 | 45 | 8:50 PM PT, 35 hit / 10 open | **+$364.27** | loss | D. Jones Jr. 3+ steals NO, 90c (3 steals) |
| ZG2QD5MOPV5JGTL6 | Dec 25 | 45 | 8:55 PM PT, 35 hit / 10 open | **+$97.25** | loss | same leg |
| UEQJPZ5L7HPP5Y6O | Dec 25 | 50 | 8:55 PM PT, 36 hit / 14 open | **+$69.28** | loss | same leg |
| HQ75XHFWWDR47ZNA | Dec 26 | 27 | 6:08 PM PT, YES at $0.009 | +$3.28 | loss (4 misses) | — |
| 3CA33EZEGQ27WYWT | Dec 26 | 10 | 8:59 PM PT | +$5.45 | win (held payout $11.25; cash-out −$0.80 vs hold) | none |
| TL4PI4DQL3ZJ6CTL | Dec 1 | 6 | settled | +$0.87 | win | none |

Implications:

- **Any post-mortem that reads `ticket_won` inherits four false wins**, three of them large. The `missed_legs_final_regrade` rows carry `realized_result = "cash_out"`, so the fix is mechanical: report `held_win` and `realized_result` side by side.
- **Cash-out was where the money came from in this window, not leg selection.** The three Dec 25 closes recovered $530.80 on tickets that would have lost $18.92 in stake. That is a statement about these three tickets, not about cash-out policy; live auto-cash-out stays locked off and nothing here proposes changing that.
- **Multiplier efficiency.** Both held wins had ask products of 0.53 (6 legs) and 0.43 (10 legs). No ticket with more than 10 legs won when held. This matches CLA-456 (all wins at 5x or shorter) and CLA-488 (short tickets hold most of the expected wins).

---

## 4. The seven findings as ticket post-mortems

### 4.1 Finding 1 — base-rate prior shift (Zajac and Dyrek)

**Construction.** On each test date D, fit a one-parameter logit shift δ_k by Newton's method (4 steps from 0) on trailing unique legs in class k, and a pooled shift δ_pool on all trailing legs. Shrink with δ = n/(n+50)·δ_k + 50/(n+50)·δ_pool, and set p_shift = σ(logit(ask) + δ). Shift flag: p_shift − ask ≤ −0.02.

**Leg level (5,019 unique test legs, 16 dates).**

| Slice | n | Hit | Ask | Gap (pp) | SE (date-clustered) | Brier ask | Brier shift |
|---|---|---|---|---|---|---|---|
| All | 5,019 | 86.23% | 87.04% | −0.80 | 0.60 | 0.1130 | 0.1134 |
| Ask ≥ 0.90 | 2,223 | 91.81% | 92.75% | −0.94 | 0.57 | 0.0747 | 0.0748 |
| Shift-flagged | 515 | 85.05% | 85.76% | −0.71 | 2.85 | — | — |
| Not flagged | 4,504 | 86.37% | 87.18% | −0.81 | 0.63 | — | — |

Flagged legs miss their asks by the same margin as unflagged legs, so the shift does not sort placed legs.

**Ticket level** (§5): standalone, the shift drop kills 16 vs 11.5 expected (z 3.24). Applied after the hand rules, it is null: 1 vs 0.32 expected, placebo 1 vs 1.15. The standalone signal is the `*PROT` <96c class re-learned. CLA-682 found the same thing at leg level ("96c floor dominates"). **Verdict: do not deploy.**

### 4.2 Finding 2 — weighting changes the sign of calibration (Kampakis et al.)

Kalshi volume is not on disk. Our own analogue is **exposure weighting**: weight each leg by the number of tickets it sat on (copies), or by ticket stake, instead of counting it once.

| Class | Unique | Copies | Gap by count | Gap by copy | Gap by stake |
|---|---|---|---|---|---|
| **All priced legs** | 5,075 | 9,834 | **−0.80** | **−1.83** | **−2.30** |
| nba pyS b80 | 456 | 716 | +0.58 | −4.31 | −2.27 |
| nba pn b80 | 742 | 1,355 | +1.72 | −0.39 | −3.11 |
| ncaab pn b90 | 136 | 342 | +0.40 | −2.93 | −1.65 |
| nhl pyS b80 | 48 | 70 | +2.00 | −0.50 | −3.95 |
| ncaab pn b80 | 159 | 282 | −4.76 | −0.82 | −0.48 |
| nba pyP b90 | 209 | 811 | −5.78 | −7.18 | −6.67 |
| nfl pyP b80 | 58 | 100 | −20.60 | −18.94 | −12.31 |
| nba pyP b96 | 58 | 200 | +2.43 | +2.15 | +2.07 |

Stake weighting covers only tickets with a `tl2` stake, which is most of December 1–23.

**Reading.** The tables that every prior brief has used (unique-leg counts) understate the miss excess that actually hits tickets by a factor of about 2–3. That is not evidence that reuse *causes* misses: CLA-488 showed the reuse gradient is mostly class mix. It does mean that a few heavily reused misses dominate ticket losses. The largest-copy missed legs were a `*PROT` B. Ingram 2+ assists YES on 13 tickets (Dec 26), McDavid 3+ points NO on 13 (Dec 3), four Dec 3 NBA standard YES legs on 12 each, and N. Claxton 10+ rebounds NO on 12 (Dec 26). The ticket-level kill test on a `ticket_reuse` drop is null (11 vs 10.8, z 0.45), so the right fix is a cap on concentration, not a hit-rate veto.

### 4.3 Finding 3 — select by the estimand, not by fit (Chen and Lim)

Ranking the ten rules in §5 by leg-level Brier and by the ticket-level estimand (kills vs expectation after the existing rules) gives different winners. By leg Brier nothing beats the raw ask. By standalone ticket z, the shift (3.24) and naive LTT (3.70) look best. By the incremental estimand, which is what a new rule would actually add, all of them are null. The only rule whose estimand survives forward is the existing `*PROT` <96c floor (§6). The finding's lesson applied here: **score candidate leg rules by the incremental ticket kill test against placebo**, not by standalone z or in-sample Brier.

### 4.4 Finding 4 — sorting, not calibration

Within-ticket AUC on losing tickets: over every (miss, hit) pair on the same ticket, the share where the miss had the lower score (ties count ½).

| Score | Pairs | AUC |
|---|---|---|
| Ask at submit | 54,356 | 0.596 |
| Mid at last pre-placement quote | 14,969 | 0.605 |
| Model `model_p` | 28,852 | 0.598 |
| Prior-shifted ask | 54,072 | 0.589 |
| **Model − ask ("edge")** | 28,852 | **0.444** |

Pairs are not independent: reused legs and same-game legs repeat across tickets, so read these as descriptive. The ordering is clear, though: the market sorts a little better than the model, recalibration cannot add sorting, and **legs the model rated above their ask missed more often**. Model edge should not be used to pick legs. This agrees with the standing priority and with CLA-715 (model EV null).

### 4.5 Finding 5 — multiplicity-controlled risk control (Learn-then-Test)

**Construction.** On test date D, for each class k with at least 20 trailing unique legs: z_k = (H − Σa + 0.5)/√Σa(1−a), where H is trailing hits and Σa is the trailing ask sum, and p_k = Φ(z_k), a lower-tail test of "class hits at its ask". **Bonferroni block:** p_k ≤ 0.10/K_D, where K_D is the number of eligible classes that day. **Naive block:** p_k ≤ 0.05.

| Variant | Fired | Legs blocked | Hit vs ask on blocked legs |
|---|---|---|---|
| Bonferroni | nfl pyP b80 on Dec 26 | 35 | 68.6% vs 85.3% |
| Naive | nba pyP b90 (Dec 22, 25, 26); nfl pyP b80 (Dec 26); ncaab pn b80 and ncaab pyS b90 (Dec 21) | 166 | nba pyP b90: 87.1% vs 92.5%; ncaab pn b80: 90.9% vs 88.1% (a false block) |

A **certify-only** variant (allow a class only when its trailing hit rate is significantly at or above its ask) would have certified no class on any date: no cell reaches significance with 16 dates of data, so it would have blocked every ticket.

Ticket level: naive LTT alone kills 5 vs 1.45 expected (z 3.70). After the hand rules it is 0 vs 0.25, matching the placebo's 0 vs 0.28. **Verdict:** it is a useful *monitor* that would have raised NBA `*PROT` 90–96c on December 22 and NFL `*PROT` under 90c on December 26 without a human, but it adds no hit rate over the rules already in force. The Bonferroni form is too slow to act on; the naive form produces false blocks (NCAAB NO 80–90c). Keep it as a shadow alarm, not a gate.

### 4.6 Finding 6 — hobby repos

There is nothing to post-mortem; no ticket used repo-derived inputs.

### 4.7 Finding 7 — 80%+ favourites calibrated

| Slice | Unique legs | Hit | Ask | Dates |
|---|---|---|---|---|
| Game-line YES, ask ≥ 0.80 | 234 | 86.75% | 90.36% | 2 (233 on Dec 23) |
| Game-line NO, ask ≥ 0.80 | 450 | 90.22% | 91.07% | many |

On our tickets the favourite-YES result fails (−3.6 pp), but it rests on one NBA slate and the date-clustered SE is meaningless with 2 dates. It neither confirms nor contradicts the external result. Do not build a rule on it; re-test once 5 or more slates exist.

---

## 5. Two-sided counterfactuals, all 265 tickets

"Drop" means rebuild the ticket without the flagged legs. Columns:

- **Rescued** (fully priced tickets): losers that become held wins, observed vs expected. Expected = Σ (A_keep − A) = Σ A_keep·(1 − A_drop), where A_keep is the ask product of the kept legs, A_drop that of the dropped legs, and A that of the whole ticket.
- **Passed winners**: held winners that contained a flagged leg. Under drop-leg they still win, at a lower multiplier; under skip-ticket they are lost.
- **Kill test**: tickets whose kept legs all hit and whose dropped legs were all priced. Observed = dropped set had a miss; expected = 1 − Π a_drop. z = (obs − exp)/√Σ p(1−p).

| Rule | Tickets hit | Legs dropped | Misses dropped | Rescued obs / exp | Passed winners | Kill obs / exp | z |
|---|---|---|---|---|---|---|---|
| shift2 (p_shift − ask ≤ −2 pp) | 142 | 1,309 | 200 | 16 / 5.58 | 0 | 16 / 11.51 | 3.24 |
| LTT Bonferroni | 17 | 104 | 31 | 0 / 0.07 | 0 | — | — |
| LTT naive | 42 | 650 | 103 | 5 / 1.43 | 0 | 5 / 1.45 | 3.70 |
| `*PROT` YES < 96c | 63 | 1,631 | 289 | 23 / 10.08 | 0 | 23 / 19.08 | 2.76 |
| NCAAB | 102 | 1,173 | 194 | 4 / 4.78 | 0 | 4 / 3.79 | 0.47 |
| hand = `*PROT` < 96c or NCAAB | 160 | 2,804 | 483 | 27 / 14.98 | 0 | 27 / 22.87 | 2.77 |
| hand + LTT naive | 164 | 2,875 | 489 | 27 / 15.14 | 0 | 27 / 22.87 | 2.77 |
| width ≥ 3c | 142 | 560 | 100 | 2 / 1.09 | 0 | 2 / 1.04 | 1.69 |
| all player NO | 213 | 5,237 | 654 | 38 / 38.76 | 1 | 38 / 36.89 | 0.93 |
| `ticket_reuse` flag | 62 | 1,773 | 287 | 11 / 8.24 | 0 | 11 / 10.81 | 0.45 |

**Incremental after the hand rules, with an ask-matched placebo** (each dropped leg is replaced by the kept leg on the same ticket with the nearest ask, without replacement):

| Rule on non-hand legs | Kill n | Obs / exp | z | Placebo obs / exp | Placebo z |
|---|---|---|---|---|---|
| shift2 | 9 | 1 / 0.32 | 1.24 | 1 / 1.15 | −0.22 |
| LTT naive | 8 | 0 / 0.25 | −0.51 | 0 / 0.28 | −0.54 |
| width ≥ 3c | 8 | 0 / 1.34 | −1.27 | 1 / 1.47 | −0.43 |
| player NO | 53 | 48 / 46.57 | 0.73 | 1 / 1.65 | −0.78 |

Placebos for the standalone rules could rarely be built (1–3 tickets): the dropped classes make up most of the ticket, so there are not enough ask-matched substitutes. The standalone z values must therefore be read against the "rescued exp" column. Rescues run at about 1.8–2.9 times expectation for shift2, `*PROT` <96c and hand, and at 1.0 for player NO. That is the same split the kill tests give.

**Reading:** every Findings-derived signal that looks strong on its own is the `*PROT` YES under-96c class seen through a different lens. Once the hand rules are in, nothing from the discovery file adds hit rate. Dropping all player NO legs is pure shortening: it rescues exactly as many tickets as the asks predict.

---

## 6. Forward check on the new Dec 25–26 tickets

These 71 tickets are absent from every earlier ticket panel. CLA-456's tl2 covers them only in part, and the CLA-488 and CLA-715 panels end on December 23.

| Test | Result |
|---|---|
| `*PROT` YES < 96c, unique legs | 259, hit **83.4%** vs ask 88.4% (−5.0 pp) |
| `*PROT` YES ≥ 96c, unique legs | **56/56** (ask 97.9%) |
| Player NO, unique legs | 309, hit 90.9% vs ask 86.7% (+4.2 pp) |
| Kill test, drop `*PROT` < 96c | 20 vs 16.14 expected, z **2.75** |
| Tickets with no hand-rule leg | 39 (32 priced): 1 held win vs 1.53 expected |
| Tickets with a hand-rule leg | 32: 0 wins vs 1.48 expected |

Over the full window: unflagged tickets won 2 vs 4.36 expected (P(≤2) ≈ 0.19), and flagged tickets won 0 vs 4.20 (P(0) ≈ 0.015). That extends CLA-488's split (5 vs 7.52 unflagged; 2 vs 7.23 flagged) to new tickets. **The `*PROT` ≥96c floor is the one rule this pass confirms forward.** Only 2 slates are involved, so it does not count as a promotion-grade sample on its own.

### Near-miss attribution, Dec 25–26 (one- or two-miss tickets)

- **D. Jones Jr. (DEN, Dec 25):** 3+ steals NO (90c) was the only miss on 3 tickets of 45–50 legs, which were then cashed out. 8+ rebounds NO (85c) was one of two misses on 2 tickets of 35 legs (the other was E. Wilson 90+ rush yards NO, 87c). **One player, two NO ceilings, five tickets.**
- **MIA 8+ rebounds `*PROT` YES (90c, Dec 25):** sole miss on 4 tickets (5–17 legs) and one of two misses on a fifth. It is under 96c, so the hand rule would have removed it.
- **B. Stirtz 5+ points:** `*PROT` (80c) sole miss on a 19-leg ticket; the standard leg (unpriced) sole miss on a 5-leg ticket.
- **A. Thompson 4+ rebounds YES (93c, Dec 26):** sole miss on a 27-leg ticket. This one is legitimate variance; no rule catches it.

Over all 74 misses on 1–2-miss tickets in December: NHL player NO 80–90c (17 copies, 9 unique), NBA player NO 80–90c (10, 7), NBA player NO 90–96c (6, 4), NBA standard YES 80–90c (6, 6), and NBA `*PROT` 90–96c (5 copies, **1 unique**). Near-miss counts are dominated by copies of a few legs.

---

## 7. What would have raised ticket hit rates

Ranked by evidence. Every item is a shadow proposal until Blaine approves it.

| # | Fix | Evidence here | What it would have done |
|---|---|---|---|
| 1 | **Concentration cap**: a leg on at most 3 tickets per slate and 2 per wave; a player on at most 2 tickets per slate when the leg is a NO ceiling. Combine with a **lint that blocks player NO ceilings** on threshold-type stats (steals, blocks, rebounds) where the line is at most 1 above the player's trailing median. This enforces the existing "No player NO ceiling traps" order in code. | Exposure-weighted gap −1.83 pp vs −0.80 pp by count; Dec 25: 2 legs from one player killed 5 tickets, and 1 `*PROT` leg killed 5 | Kept the 3 Dec 25 cash-out tickets and 2 more alive into the final minutes, where they would have been held wins only if the replacement legs hit. It is a variance control (CLA-488: X2 cap 24 kills vs 21.9 expected), so the gain is spread, not a raised mean hit rate. |
| 2 | **`*PROT` YES ≥ 96c floor**, already ordered | Forward Dec 25–26: under 96c −5.0 pp, 96c+ 56/56; kill z 2.75 | Removes the 23 rescues-of-record in §5 (vs 10.1 expected) |
| 3 | **Ledger fix**: write `held_win` (all graded legs hit) and `realized_result` ∈ {settled_win, settled_loss, cash_out}; never count `cash_out` as a win in post-mortems | 4 of 6 recorded wins were cash-outs | Fixes the denominators of every later post-mortem |
| 4 | **LTT class monitor (shadow alarm)**: naive α 0.05 alerts plus a Bonferroni α 0.10/K block proposal; shown in the pre-bet audit, never auto-applied | Flagged NBA `*PROT` 90–96c on Dec 22 and NFL `*PROT` under 90c on Dec 26 | Backstop for the next bad class; no incremental hit rate today |
| 5 | **Do not** use the prior shift, a 3c width veto, model edge, or a blanket player-NO drop as leg selectors | §4.1, §4.4, §5 incremental tests null; edge AUC 0.444 | — |

Dabble 16-leg slips: there is no new graded Dabble data on disk for December 24–26. CLA-682 already found the league prior shift worse on Dabble (Brier 0.2418 vs 0.2289; 159 vs 162 slip hits), so no Dabble change is proposed. Slips stay at exactly 16 legs.

---

## 8. Shadow-output schema

One JSON line per proposed ticket, written beside the pre-bet snapshot. It is never read by the placer.

```json
{
  "schema": "cla732.findings_shadow.v1",
  "ticket_label": "D28_W1_T03",
  "slate_date": "2026-12-28",
  "asof_utc": "2026-12-28T22:10:00Z",
  "n_legs": 12,
  "ask_product": 0.271,
  "legs": [
    {"leg": "KXNBAREBPROT-...:yes", "sport": "nba", "type": "pyP", "band": "b90",
     "ask": 0.93, "mid": 0.925, "width": 0.01,
     "class_trailing_n": 209, "class_trailing_gap_pp": -5.8,
     "ltt_p": 0.012, "ltt_K": 31, "ltt_naive_alert": true, "ltt_bonf_block": false,
     "p_shift": 0.905, "shift_flag": true,
     "slate_copies": 4, "player_slate_copies": 5, "no_ceiling_lint": false,
     "hand_rule": "PROT_LT_96"}
  ],
  "flags": {"hand_rule_legs": 1, "ltt_alerts": 1, "copy_cap_breaches": 1, "no_ceiling_lint": 0},
  "would_block": true,
  "block_reasons": ["PROT_LT_96", "COPY_CAP_3"],
  "outcome": {"held_win": null, "realized_result": null, "missed_legs": null}
}
```

`outcome` is filled the next morning from final box scores. `realized_result` comes from Kalshi settlement or close rows.

---

## 9. Prototype (specification; not executed, since `python3` is refused in this runner)

```python
"""CLA-732 Findings shadow gate. Read-only. Never called by the placer."""
import math, json
from collections import defaultdict

BANDS = [(0.96, "b96"), (0.90, "b90"), (0.0, "b80")]

def band(a):
    return next(name for lo, name in BANDS if a >= lo)

def leg_type(leg):
    if leg["player"] is None:
        return "ly" if leg["side"] == "yes" else "ln"
    if leg["side"] == "no":
        return "pn"
    return "pyP" if "PROT" in leg["ticker"] else "pyS"

def class_key(leg):
    return f'{leg["sport"]}|{leg_type(leg)}|{band(leg["ask"])}'

def phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))

def trailing_stats(history, slate_date):
    """history: unique graded legs (one row per ticker:side) with slate_date < slate_date."""
    s = defaultdict(lambda: {"n": 0, "h": 0, "sa": 0.0, "v": 0.0})
    for r in history:
        if r["slate_date"] >= slate_date or not (0.02 < r["ask"] < 0.995):
            continue
        c = s[class_key(r)]
        c["n"] += 1; c["h"] += r["y"]; c["sa"] += r["ask"]; c["v"] += r["ask"] * (1 - r["ask"])
    return s

def ltt(stats, alpha_naive=0.05, alpha_fw=0.10, min_n=20):
    eligible = {k: c for k, c in stats.items() if c["n"] >= min_n}
    K = max(len(eligible), 1)
    out = {}
    for k, c in eligible.items():
        z = (c["h"] - c["sa"] + 0.5) / math.sqrt(c["v"])
        p = phi(z)
        out[k] = {"p": p, "K": K, "naive_alert": p <= alpha_naive, "bonf_block": p <= alpha_fw / K,
                  "gap_pp": 100 * (c["h"] - c["sa"]) / c["n"], "n": c["n"]}
    return out

def hand_rule(leg):
    if leg_type(leg) == "pyP" and leg["ask"] < 0.96:
        return "PROT_LT_96"
    if leg["sport"] == "ncaab":
        return "NCAAB_EXCLUDED"
    return None

def no_ceiling_lint(leg, trailing_median):
    """Player NO on a count stat whose line sits within 1 of the trailing median."""
    if leg_type(leg) != "pn" or trailing_median is None:
        return False
    return leg["stat"] in {"STL", "BLK", "REB", "AST", "3PT"} and leg["line"] - trailing_median <= 1

def shadow(ticket, history, copies, player_copies, medians, slate_date, cap_leg=3, cap_player_no=2):
    stats = trailing_stats(history, slate_date)
    alarms = ltt(stats)
    rows, reasons = [], set()
    for leg in ticket["legs"]:
        k = class_key(leg)
        a = alarms.get(k, {})
        hr = hand_rule(leg)
        lint = no_ceiling_lint(leg, medians.get(leg["player_id"]))
        cp = copies.get(leg["leg"], 0) + 1
        pcp = player_copies.get(leg.get("player_id"), 0) + 1
        if hr: reasons.add(hr)
        if cp > cap_leg: reasons.add("COPY_CAP_3")
        if leg_type(leg) == "pn" and pcp > cap_player_no: reasons.add("PLAYER_NO_CAP_2")
        if lint: reasons.add("NO_CEILING_LINT")
        rows.append({"leg": leg["leg"], "type": leg_type(leg), "band": band(leg["ask"]), "ask": leg["ask"],
                     "class_trailing_n": a.get("n"), "class_trailing_gap_pp": a.get("gap_pp"),
                     "ltt_p": a.get("p"), "ltt_K": a.get("K"), "ltt_naive_alert": a.get("naive_alert", False),
                     "ltt_bonf_block": a.get("bonf_block", False), "slate_copies": cp,
                     "player_slate_copies": pcp, "no_ceiling_lint": lint, "hand_rule": hr})
    return {"schema": "cla732.findings_shadow.v1", "legs": rows,
            "would_block": bool(reasons), "block_reasons": sorted(reasons)}
```

**Unit fixtures** (written as cases, not run):

1. A `*PROT` YES at 0.95 → `PROT_LT_96`.
2. A `*PROT` YES at 0.96 → no hand rule.
3. The same leg on a fourth ticket that slate → `COPY_CAP_3`.
4. A player NO 3+ steals where the trailing median is 2 → `NO_CEILING_LINT`.
5. A class with 25 trailing legs, H = 18, Σa = 21.3, Σa(1−a) = 3.0 → z = −1.62, p = 0.053: no naive alert; with 0.5 continuity, p > 0.05.
6. An NCAAB leg → `NCAAB_EXCLUDED`.

---

## 10. Promotion criteria

Nothing in this report goes live without Blaine's explicit yes.

- **Concentration cap and NO-ceiling lint (fix 1):** shadow for at least 10 slates. Promote if blocked legs, counted by copies, miss at least 3 pp above their asks with a date-clustered t ≥ 3.0 on at least 300 leg-copies, **and** the incremental ticket kill test after the hand rules beats its ask-matched placebo with z ≥ 2. Otherwise keep it as a pure variance cap, which is a policy question for Blaine, not a research promotion.
- **Ledger fix (fix 3):** a reporting change with no betting effect. Hand it to whoever owns `research/loss_autopsy/build_legs.py` as a spec; this worker does not edit it.
- **LTT monitor (fix 4):** alert-only. A Bonferroni block becomes a gate proposal only after it has fired on at least 3 classes, with each firing confirmed forward (blocked-class gap below −3 pp on the following 3 slates).
- **Prior shift, width veto, model-edge selector:** closed for leg selection. Reopen only if a future incremental test after the hand rules shows t ≥ 3.0 forward on 10 or more dates and 300 or more legs, with the Dec 27+ holdout still untouched.

---

## 11. Multiple-testing ledger

Variants tested in this report: 10 standalone ticket rules (§5), 4 incremental rules × 2 (real and placebo), 2 LTT variants plus a certify-only variant, 3 weightings over 26 classes, 5 within-ticket AUC scores, 2 favourite slices, and 1 forward window with 6 tests. That is **36 tested variants**, against no promotions. The only rule reported as confirmed (`*PROT` ≥96c) was set before this brief and is checked here on new data, not selected here.

## 12. Limitations

- Kill tests assume legs are independent of one another given their asks. Same-game structure and reused legs break that. CLA-456 found same-game legs on price, which limits the damage.
- Pre-placement quotes cover only 231 of 2,653 legs on December 25–26. The width and mid tests are essentially December 1–23.
- The 80%+ favourite test sits on one slate.
- Stake weighting covers only tickets with a `tl2` stake.
- The NCAAF game and spread typing quirk affects fewer than 20 legs.
- NFL legs are included here (CLA-715 excluded them), but many NFL legs on December 6–17 have null asks and are left out of the priced tests.

## 13. Reproducibility

Files in `research/claude_architect/reports/CLA-732_scripts/` (README there):

| File | Content |
|---|---|
| `pl732.jsonl` | 10,202 graded placed ticket-legs, Dec 1–26, with as-of quote fields |
| `wf732.jsonl` | 5,019 unique test legs with walk-forward class stats, shift and LTT fields |
| `tix732.jsonl` | 265 tickets with embedded leg features |
| `q2_rules.jsonl` | §5 standalone rule counterfactuals |
| `q3_kill_placebo.jsonl` | §5 kill tests, incremental rules and placebo |
| `q4_weight_sort_fav.json` | §4.2 weighting table, §4.4 AUCs, §4.7 favourites |
| `q5_exposure_fav_nearmiss.json` | overall exposure gaps, top reused misses, near-miss attribution |
| `q6_forward_dec25_26.json` | §6 forward check |
