# CLA-963 — Walk-forward validation, pass 4: candidate X handles for the "AI & Betting Alpha" list

**Worker:** Claude Architect, Worker 4 · **Run:** 2026-12-30, 07:21 to 07:50 AM PT · **Type:** research, specification and shadow prototype.

No bet or RFQ was sent. No SQLite database, `-wal` or `-shm` file was opened. No production file was edited, no daemon touched, nothing committed or pushed. `python3` is refused in this runner, so every number comes from inline `jq` run on JSON files; the Python prototype in the scripts folder is **unexecuted**. No heavy compute was needed and none was submitted.

**Evidence tags:** [M] measured in this run · [R] taken from an earlier report, named · [P] proposed, not tested.

**Holdout:** no result for a game on or after December 27, 2026 was graded or read. Two outcome-free files dated after the seal were read and are disclosed in section 11.

**Earlier passes on this heading:** CLA-197 (walk-forward), CLA-287 (prototype), CLA-385 (leg rules), CLA-476 (post-mortem), CLA-568 (cross-sport), CLA-661 (live and sharp). This pass does not repeat them. Section 2 lists what is new.

---

## 1. Verdict

**Reject. 0 promotions. Dollar exposure change: $0.**

The heading is a list of accounts to follow. It still produces no leg-probability input, and the one lead earlier passes carried forward gets smaller under this pass's test.

1. **The list has not produced an edge.** 40 specs sourced from the X scout or the external-model audit now have a verdict in `MASTER_FINDINGS.md`, four more than CLA-197 counted. All four are NO EDGE. The count stays at 0 edges; the one-sided 95% upper bound on the edge rate falls from 8.0% to 7.2%. [M §4]
2. **None of the eight candidates has been added or has posted anything new.** The daily scan has not run since Dec 26. Two other accounts were added on Dec 29 (@jaredrblock, @ParlayScience). Their posts of interest were written on Dec 29, so any claim in them is about sealed games. [M §4]
3. **The new accounts' content class is null against the Kalshi mid.** @jaredrblock posts streaks ("under 5 rebounds in six straight"). On 9,053 graded NBA legs, a six-game streak flag makes walk-forward Brier worse in 11 of 12 arms. Read as a probability, a last-10 record loses to the mid by 0.0122 ± 0.0012 Brier. Where a 9-of-10 record and the mid disagree, the mid is right: 1,584 legs hit 78.9% against a 77.8c mid. [M §6]
4. **A streak does not rescue a protected floor.** Placed `*PROT` YES floors with a streak of six or more hit 84.7% against a 90.4c ask (170 legs). Those without hit 80.3% against 86.7c (173 legs). Only the 96c+ floors held: 30 of 30. [M §6.4]
5. **The low-ixG NHL lead is a defenceman tag.** CLA-197 asked for the same sign under an as-of current-season measure before any promotion. I built one from box scores (shots on goal per 60 minutes, scaled by position). It agrees with the prior-season MoneyPuck flag on 121 of 127 players. [M §5]
   - The sign holds: flagged NO 2+ points legs at 90c+ hit 94.7% against a 92.1c mid (+2.6 ± 1.3, 170 legs); others +1.1 ± 1.2 (300 legs).
   - The flag contains every defenceman and almost nothing else. 137 of the 170 flagged legs are defencemen. The 33 flagged forwards show −0.6 ± 4.4. In the subset with a real MoneyPuck value, low-ixG forwards missed 1 of 13 against 1.1 expected.
   - A plain position tag reproduces it with no vendor file and no X account: defencemen 132 of 138 (95.7%) against a 92.2c mid, forwards 318 of 346 (91.9%) against 91.0c.
   - As a probability offset it is null in all 12 walk-forward arms (best t −1.4).
   - The defenceman-minus-forward gap is +2.5 points with z about 1.1 over the full window. It is not monotone in price: 1 miss in 50 legs at 90–92c, 5 misses in 75 at 93–95c.
6. **What stays in shadow.** One renamed ranking note (S963-1, NHL NO 2+ points on a defenceman) with a sealed forward test, and one telemetry field (S963-2, NBA 90%+ leg without a 9-of-10 record, −2.7 ± 1.5 points against the mid on 298 walk-forward test legs, no Brier gain). Neither changes a ticket, a gate or a stake. [P §9]

Leg probability stays the tight Kalshi mid. `*PROT` stays mandatory on every YES player prop. Nothing here goes live without Blaine's yes.

---

## 2. What this pass adds

| Question left open by earlier passes | Test here | Section |
|---|---|---|
| Has the list changed, and have specs since CLA-197 found anything? | File state on Dec 30, four new verdicts | 4 |
| CLA-197 promotion criterion 4: does the low-ixG flag keep its sign under an as-of current-season measure? | Box-score twin, calibrated without outcomes, on 2,400 graded NHL legs | 5 |
| CLA-385 said "the flag is not just defenceman" on 33 forward legs. Does that hold? | Position split of twin and of true flag | 5.3 |
| Blaine suggested accounts like @jaredrblock on Dec 29. Does streak content help 90%+ legs or protected floors? | As-of streak features on 9,488 NBA legs and 343 placed `*PROT` floors | 6 |
| Sealed forward test | Outcome-free counts for Dec 27, frozen rules | 9.4 |

Not repeated: the post funnel and author cohorts (CLA-197), MoneyPuck vendor features and the goalie prior (CLA-197), ticket post-mortem (CLA-476), team ratings across six sports (CLA-568), capture lag and the hold-only gate (CLA-661).

---

## 3. Data and method

| Source | Rows | Used for |
|---|---|---|
| `research/discovery/x_research/tracked_authors.json` (updated Dec 29, 8:39 PM PT) | 49 authors | List state |
| `research/discovery/x_research/seen_posts.json` (last written Dec 26, 7:16 PM PT) | unchanged since CLA-197 | Scan state |
| `research/freebuff_runs/MASTER_FINDINGS.md` | 40 spec ids with the XRES or EXT prefix | Spec verdicts |
| `data/raw/grading/espn_nhl_4*.json` | 338 files; 317 final games before Dec 27; 11,412 skater-game rows; 790 skaters; Oct 28–Dec 26 | As-of shot rates |
| `CLA-921_scripts/j921.jsonl` | 2,400 graded `KXNHLPTS` legs, Dec 3–26, 15 dates, mid 30 minutes before start | NHL leg test |
| `CLA-287_scripts/s2c_dec27.jsonl` | 160 pre-game rows for Dec 27, outcome field empty on all 160 | Prior-season ixG values (131 players); sealed-test counts |
| `CLA-956_scripts/e956.jsonl` | 7,606 NBA player-games of 2026-27, Oct 20–Dec 25 | As-of streaks |
| `CLA-956_scripts/l956.jsonl` | 9,488 graded NBA legs, Dec 3–25, 17 dates (points 3,347; rebounds 3,632; assists 2,509) | NBA leg test |
| `CLA-956_scripts/p956.jsonl` | 343 placed `*PROT` YES floors, Dec 21–26, 4 dates | Protected floors |
| `CLA-921_scripts/dab921.jsonl` | 545 graded Dabble NHL legs with a position | Dabble cross-check |

**Files that are gone.** The MoneyPuck season files (`ext007_work/cache/`) and the CLA-197 extracts were archived. The prior-season ixG value survives only on the 160 Dec 27 shadow rows, which is why the twin is calibrated on those players.

**Walk-forward design.** Dates are sorted. The first four dates are burn-in. For each later date two models are refit on earlier dates only:

- model A: `lo(p) = lo(mid) + a`
- model F: `lo(p) = lo(mid) + a + b·f`, with a ridge penalty of 0.5 on `b`

where `lo` is log-odds. The feature's value is `Brier(F) − Brier(A)` on the test date. Negative is better. Standard errors are clustered by date. Bucket tables give hit rate minus mean mid in points, with the same clustering. Exact tails are Poisson-binomial on each leg's own miss probability.

**Leak control.**

- Every as-of feature uses games dated strictly before the leg's date.
- The twin's two scaling constants are fitted on (prior-season ixG, shots per 60) pairs for 127 players. No leg outcome enters. They do use shot counts through Dec 26, so they are a league constant fixed after the test window, not a walk-forward quantity. They are ratios of means and should move little by date.
- The ESPN box table holds about half the schedule (317 games). A per-60 rate does not need every game, but the requirement of 8 prior games is counted within this table.

---

## 4. Process: the list and its specs on Dec 30 [M]

| Item | CLA-197 (Dec 27) | Now (Dec 30) |
|---|---|---|
| Daily scan files | 6 dates, last Dec 26 | No scan since Dec 26; the live-list listener has been paused since Dec 27 |
| Tracked authors | 47 | 49 |
| Candidates from the heading in the tracked file | 0 of 8 | 0 of 8 |
| Specs with a verdict | 36 | 40 |
| Specs graded as a betting edge | 0 | 0 |
| One-sided 95% upper bound on the edge rate | 8.0% | 7.2% |

**New verdicts.** XRES-040 (order-book microprice entry gate): NO EDGE. XRES-041 (segment Kelly): NO EDGE. XRES-LIVE-2136944352773779512 (external simulation watchlist): NO EDGE with 0 graded outcomes. XRES-043 has no summary of its own; its two children (FBQ-842, FBQ-862) both report NO EDGE, with the model-positive set at −3.67% return per fill.

**New authors, both added Dec 29 under GB-199, tier `medium`, one post of interest each.**

| Handle | Why it was added (from the file) | Post written (decoded from the post id) |
|---|---|---|
| @jaredrblock | Daily NBA prop trends and streaks plus injury notes. "Trend/streak claims are UNPROVEN until graded prospectively." | Dec 29, 12:25 PM PT |
| @ParlayScience | Shot-zone defence cards; method reproduced in `research/data_arch/shot_science.py` | Dec 29, 6:03 AM PT |

Both posts postdate the seal, so neither can be graded now. Their content class can be tested on earlier data, and section 6 does that for streaks. Shot-zone matchup content was already scored on NBA legs by the possession-type and self-creation briefs (CLA-349, CLA-911, CLA-930): null against the mid. I did not rerun it.

The eight candidates are unchanged: @MoneyPuckdotcom 4 logged posts and 0 claims, @EvolvingHockey 0 posts, six brand handles unverified [R CLA-661]. Web access is withheld in this runner, so they stay unverified.

---

## 5. NHL: the low-ixG lead under an as-of twin [M]

### 5.1 The twin, calibrated without outcomes

```
sog60      = 3600 × (shots on goal) / (time on ice, seconds), games before the leg date, at least 8 games
twin_ixg60 = k_pos × sog60        k_D = 0.06425   k_F = 0.13517
flag       = twin_ixg60 < 0.591   (CLA-197's frozen cut)
```

`k_pos` is mean prior-season ixG/60 divided by mean current shots per 60, by position, on the Dec 27 slate players.

| | n | Mean ixG/60 (2025-26) | Mean shots/60 (2026-27) | r within group |
|---|---|---|---|---|
| Defencemen | 36 | 0.297 | 4.63 | 0.62 |
| Forwards | 91 | 0.898 | 6.65 | 0.52 |
| All, raw shots/60 | 127 | | | 0.64 |
| All, twin | 127 | | | **0.83** |

Flag agreement at 0.591: both low 38, both high 83, MoneyPuck low and twin high 2, MoneyPuck high and twin low 4. **121 of 127 (95.3%).**

Leg join: 2,376 of 2,400 legs match an ESPN player (99.0%); 2,287 have 8 or more prior games.

### 5.2 Bucket table: NO points legs, ask 90c or more, quote narrower than 5c, 8+ prior games

| Cell | n | Dates | Misses | Expected at mid | Hit % | Mid c | Ask c | Hit − mid |
|---|---|---|---|---|---|---|---|---|
| NO 2+, twin low | 170 | 14 | 9 | 13.5 | 94.7 | 92.1 | 93.0 | +2.6 ± 1.3 |
| NO 2+, twin high | 300 | 15 | 24 | 27.3 | 92.0 | 90.9 | 91.9 | +1.1 ± 1.2 |
| NO 3+, twin low | 45 | 13 | 3 | 3.3 | 93.3 | 92.6 | 93.4 | +0.7 ± 3.0 |
| NO 3+, twin high | 137 | 15 | 13 | 11.0 | 90.5 | 91.9 | 92.8 | −1.4 ± 2.1 |

NO 2+ by date block:

| Block | Twin low: n, hit %, mid, gap | Twin high: n, hit %, mid, gap |
|---|---|---|
| Dec 3–6 | 57, 91.2, 92.1, −0.9 ± 1.0 | 96, 90.6, 91.0, −0.3 ± 1.3 |
| Dec 7–12 | 67, 94.0, 91.6, +2.4 ± 2.1 | 114, 92.1, 90.8, +1.3 ± 1.7 |
| Dec 16–21 | 27, 100.0, 92.2, +7.8 ± 4.3 | 46, 91.3, 91.3, 0.0 ± 3.6 |
| Dec 26 (one date) | 19, 100.0, 93.4, +6.6 | 44, 95.5, 90.6, +4.9 |
| **Dec 7–26** | **113, 96.5, 92.1, +4.4 ± 2.0** (4 misses, 9.0 expected) | **204, 92.6, 90.9, +1.8 ± 1.6** (15 misses, 18.6 expected) |

- The sign CLA-197 asked for is there: twin-low legs beat their mid in every block after Dec 6.
- Unflagged legs also ran above their mid after Dec 6. The flagged-minus-other gap is +1.5 points over the full window and +2.6 over Dec 7–26. With root-sum-square errors that is z 0.9 and 1.0. Both cells share dates, so those are conservative.
- CLA-287 reported 113 of 115 for the MoneyPuck flag on Dec 7–26. The twin gives 109 of 113. The twin recovers the cell with two more misses.

Cross-table on the 145 NO 2+ legs whose player has a real MoneyPuck value:

| MoneyPuck flag | Twin flag | n | Misses | Expected | Hit − mid |
|---|---|---|---|---|---|
| low | low | 43 | 1 | 3.5 | +5.8 ± 2.9 |
| low | high | 9 | 1 | 0.8 | −2.7 |
| high | low | 13 | 1 | 1.1 | +0.8 |
| high | high | 80 | 8 | 7.2 | −1.0 ± 3.5 |

The disagreement cells hold 22 legs. They cannot say which measure carries the effect.

### 5.3 The flag is a position tag

| Cell (NO 2+, ask ≥ 90c, width < 5c) | n | Players | Misses | Expected at mid | Hit − mid |
|---|---|---|---|---|---|
| Twin low, defenceman | 137 | | 6 | 10.6 | +3.4 ± 2.0 |
| Twin high, defenceman | 0 | | | | |
| Twin low, forward | 33 | | 3 | 2.8 | −0.6 ± 4.4 |
| Twin high, forward | 300 | | 24 | 27.3 | +1.1 ± 1.2 |
| MoneyPuck low, defenceman | 43 | 17 | 1 | 3.4 | +5.7 ± 2.9 |
| MoneyPuck high, defenceman | 0 | | | | |
| MoneyPuck low, forward | 13 | 4 | 1 | 1.1 | +0.7 ± 7.3 |
| MoneyPuck high, forward | 93 | 30 | 9 | 8.3 | −0.8 ± 3.0 |

- No defenceman sits above the cut on either measure. Every defenceman is flagged.
- Flagged forwards are 33 legs on the twin and 13 legs on the real value. Neither shows an effect. CLA-385's "+5.1 ± 3.0 on 33 forward legs" does not replicate on the as-of measure.
- So the lead reads: **NO 2+ points on a defenceman at 90c or more.** It needs a roster position, which is known before the game. It needs no MoneyPuck file and no X account.

### 5.4 Position cells, with exact tails

All NO 2+ legs at ask 90c or more and width under 5c that carry a position (484 legs; no games-played requirement).

| Cell | n | Players | Misses | Expected at mid | Expected at ask | Hit % | Mid c | Ask c | Hit − mid (date SE; game SE) | P(this few misses) at mid; at ask |
|---|---|---|---|---|---|---|---|---|---|---|
| Defencemen, Dec 3–26 | 138 | 50 | 6 | 10.7 | 9.4 | 95.7 | 92.2 | 93.2 | +3.4 (2.0; 1.7) | 0.082; 0.163 |
| Forwards, Dec 3–26 | 346 | 125 | 28 | 31.2 | 27.9 | 91.9 | 91.0 | 91.9 | +0.9 (1.1; 1.5) | 0.31; 0.56 |
| Defencemen, Dec 3–6 | 41 | | 4 | 3.1 | | 90.2 | 92.5 | 93.4 | −2.2 ± 3.5 | |
| Defencemen, Dec 7–12 | 52 | | 2 | 4.3 | | 96.2 | 91.7 | 92.7 | +4.5 ± 3.2 | |
| Defencemen, Dec 16–26 | 45 | | 0 | 3.3 | | 100.0 | 92.7 | 93.6 | +7.3 ± 3.8 | |
| Defencemen, Dec 7–26 | 97 | 46 | 2 | 7.6 | 6.7 | 97.9 | 92.1 | 93.1 | +5.8 (2.5; 1.6) | 0.015; 0.032 |
| Forwards, Dec 7–26 | 230 | 109 | 17 | 20.8 | 18.5 | 92.6 | 91.0 | 91.9 | +1.6 (1.5; 1.8) | 0.23; 0.41 |
| Defencemen, Dec 26 only | 20 | 20 | 0 | 1.3 | 1.2 | 100.0 | | | | 0.25; 0.30 |

By ask band (Dec 3–26):

| Ask | Defencemen: n, misses, expected, gap | Forwards: n, misses, expected, gap |
|---|---|---|
| 90–92c | 50, 1, 4.9, +7.8 ± 2.8 | 216, 21, 21.7, +0.3 ± 1.4 |
| 93–95c | 75, 5, 5.2, +0.3 ± 3.1 | 121, 7, 9.1, +1.7 ± 1.8 |
| 96c+ | 13, 0, 0.6, +4.7 | 9, 0, 0.5, +5.1 |
| 85–90c (below the 90c universe) | 83, 9, 11.3, +2.8 ± 2.9 | 349, 51, 48.4, −0.7 ± 2.4 |
| under 85c | 124, 28, 27.0, −0.8 ± 3.0 | 634, 126, 150.0, +3.8 ± 2.2 |

Readings:

- Over the whole window the defenceman cell is 6 misses against 9.4 expected at the ask. That has a chance of 16% with no edge. Against the mid it is 8%.
- The Dec 7–26 number (2 misses against 7.6) looks strong, but Dec 7 is CLA-197's cut date for a different feature. For a position tag there is no reason to drop Dec 3–6, where defencemen ran below their mid. The honest figure is the full window.
- The gap is not monotone in price. It sits at 90–92c and vanishes at 93–95c. A real mispricing of defencemen would not skip the band where their legs are most common.
- Defenceman minus forward: +2.5 points over the full window, z about 1.1; +4.2 over Dec 7–26, z 1.4 to 1.8 depending on clustering.
- Power-play role does not explain it. Defencemen with under 10% of team power-play time: 106 legs, +2.7 ± 2.2. With more: 32 legs, +5.7 ± 3.8. The direction matches CLA-476 (power-play regulars hit NO ceilings more often), on too few legs to count.

### 5.5 Walk-forward Brier

Eleven test dates (Dec 7–26). Negative is better.

| Band (NO legs, width < 5c) | Feature | n | Base Brier of mid | F − A ± SE | Folds worse |
|---|---|---|---|---|---|
| NO 2+, ask ≥ 90c | twin flag | 317 | 0.0565 | −0.00002 ± 0.00007 | 4 of 11 |
| | twin, continuous | 317 | | +0.00019 ± 0.00013 | 6 |
| | defenceman | 327 | 0.0550 | −0.00006 ± 0.00010 | 5 |
| NO 2+ and 3+, ask ≥ 90c | twin flag | 443 | 0.0613 | −0.00007 ± 0.00005 | 3 |
| | twin, continuous | 443 | | +0.00016 ± 0.00012 | 5 |
| | defenceman | 453 | 0.0601 | −0.00020 ± 0.00019 | 2 |
| NO 2+, ask 85–90c | twin flag | 281 | 0.1139 | +0.00036 ± 0.00018 | 7 |
| | twin, continuous | 281 | | −0.00021 ± 0.00040 | 5 |
| | defenceman | 291 | 0.1107 | −0.00004 ± 0.00025 | 3 |
| All NO legs | twin flag | 1,503 | 0.1265 | −0.00004 ± 0.00021 | 4 |
| | twin, continuous | 1,503 | | +0.00003 ± 0.00013 | 5 |
| | defenceman | 1,548 | 0.1264 | 0.00000 ± 0.00016 | 5 |

- No arm reaches t −2. The best is −1.4. The largest gain is 0.3% of base Brier.
- Against the raw mid (no refit) the defenceman model on NO 2+ at 90c+ is −0.00013 ± 0.00027.
- The fitted defenceman coefficient starts negative (−0.19 on Dec 7), is near zero on Dec 9–10, turns positive on Dec 11 (+0.21) and reaches +0.40 log-odds by Dec 26. A model that had to learn it in time gained nothing.

**NHL conclusion.** Criterion 4 of CLA-197 is met in sign only. The lead is re-labelled as a defenceman tag, its evidence is z 1.1 to 1.7 depending on the cut, and it adds nothing as a probability. It stays in shadow as S963-1.

---

## 6. NBA: streak content from the newly added account [M]

### 6.1 Features

For each leg, from the player's 2026-27 games before the leg date:

```
hit_g   = (stat ≥ thr) for a YES leg, (stat < thr) for a NO leg, in prior game g
streak  = consecutive most-recent prior games with hit_g true
l10     = hits in the last 10 prior games (needs 10)
claim_p = (l10 + 1) / 12          the streak read as a probability
```

"Under 5 rebounds in six straight" is `streak ≥ 6` on NO 5+ rebounds. 9,831 rows; median 17 prior games; 38% have a streak of six or more. Analysis rows: width 5c or less and at least 6 prior games (9,053 standard legs).

### 6.2 Bucket table by streak length

| Band | Streak | n | Hit % | Mid c | Ask c | Hit − mid |
|---|---|---|---|---|---|---|
| YES floors, mid ≥ 90c | 6 or more | 400 | 93.3 | 92.9 | 93.7 | +0.4 ± 0.9 |
| | under 6 | 245 | 92.2 | 92.4 | 93.2 | −0.1 ± 1.3 |
| | 0 | 38 | 92.1 | 92.8 | 93.6 | −0.7 ± 4.0 |
| | 1–2 | 91 | 95.6 | 92.3 | 93.1 | +3.3 ± 2.3 |
| | 3–5 | 116 | 89.7 | 92.3 | 93.1 | −2.6 ± 2.3 |
| | 6–9 | 112 | 92.9 | 92.3 | 93.2 | +0.5 ± 2.1 |
| | 10 or more | 288 | 93.4 | 93.1 | 93.9 | +0.3 ± 1.0 |
| NO ceilings, mid ≥ 90c | 6 or more | 1,116 | 94.1 | 93.8 | 94.8 | +0.3 ± 0.6 |
| | under 6 | 520 | 92.7 | 92.9 | 93.8 | −0.2 ± 1.3 |
| | 0 | 100 | 93.0 | 93.3 | 94.2 | −0.3 ± 2.9 |
| | 1–2 | 195 | 92.8 | 92.8 | 93.7 | 0.0 ± 1.7 |
| | 3–5 | 225 | 92.4 | 92.8 | 93.7 | −0.3 ± 1.3 |
| | 6–9 | 233 | 91.0 | 93.2 | 94.2 | −2.3 ± 1.8 |
| | 10 or more | 883 | 94.9 | 94.0 | 94.9 | +0.9 ± 0.6 |
| Mid 40–70c (where streak posts usually sit) | 6 or more | 113 | 67.3 | 63.7 | 64.5 | +3.5 ± 2.5 |
| | under 6 | 573 | 64.7 | 63.9 | 64.7 | +0.8 ± 1.9 |
| | 6–9 | 76 | 73.7 | 64.0 | 64.7 | +9.7 ± 4.6 |
| | 10 or more | 37 | 54.1 | 63.3 | 64.2 | −9.2 ± 9.3 |
| All legs | 6 or more | 3,484 | 87.4 | 87.0 | 87.8 | +0.4 ± 0.4 |
| | under 6 | 5,569 | 79.9 | 79.9 | 80.7 | 0.0 ± 0.6 |
| | 0 | 1,409 | 77.4 | 78.6 | 79.4 | −1.1 ± 0.9 |

Legs with long streaks hit more often (87.4% against 79.9%) and are priced for it (87.0c against 79.9c). No row is monotone in streak length once the mid is taken out. The two large cells in the 40–70c band have opposite signs on 76 and 37 legs.

### 6.3 Walk-forward Brier and the claim read as a probability

Thirteen test dates. Negative is better.

| Band | n | Base Brier | Streak ≥ 6 | Streak ≥ 10 | Streak = 0 |
|---|---|---|---|---|---|
| YES floors, mid ≥ 90c | 569 | 0.0727 | +0.00023 ± 0.00017 | +0.00019 ± 0.00012 | +0.00012 ± 0.00011 |
| NO ceilings, mid ≥ 90c | 1,399 | 0.0607 | +0.00030 ± 0.00022 | +0.00007 ± 0.00013 | +0.00014 ± 0.00016 |
| Mid 40–70c | 595 | 0.2273 | +0.00011 ± 0.00039 | +0.00078 ± 0.00098 | +0.00030 ± 0.00058 |
| All legs | 7,836 | 0.1356 | +0.00002 ± 0.00007 | +0.00008 ± 0.00005 | −0.00003 ± 0.00005 |

Eleven of twelve arms are worse than the intercept-only model. None is better by one standard error.

The streak as a stated probability, on 8,926 legs with 10 or more prior games:

| Measure | Value |
|---|---|
| Brier, Kalshi mid | 0.1343 |
| Brier, `claim_p` | 0.1465 |
| Difference | **+0.0122 ± 0.0012** (z 10, mid better) |
| 9 or 10 of last 10, mid under 85c | 1,584 legs, hit 78.9%, mid 77.8c (+1.1 ± 0.9); the record implies 83–92% |
| 10 of last 10, mid under 85c | 467 legs, hit 77.7%, mid 78.7c (−1.0 ± 1.8); the record implies 92% |
| 6 or fewer of last 10, mid 85c or more | 80 legs, hit 88.8%, mid 88.6c (+0.2 ± 4.4) |
| Points floors, 9+ of last 10 | 445 legs, hit 83.6%, mid 83.3c (+0.3 ± 1.8) |
| Points floors, 8 or fewer | 647 legs, hit 75.6%, mid 78.2c (−2.6 ± 1.6) |

When a perfect last-10 record and the market disagree, the market's 78.7c is right and the record's 92% is wrong by 14 points.

**One cell, logged not acted on.** 90%+ legs without a 9-of-10 record ran below their mid on both sides:

| 90%+ legs | 9+ of last 10 | 8 or fewer |
|---|---|---|
| YES floors | 497, 93.6 vs 92.9 (+0.7 ± 0.9) | 138, 89.9 vs 92.0 (−2.1 ± 1.7) |
| NO ceilings | 1,409, 94.3 vs 93.7 (+0.7 ± 0.5) | 207, 90.3 vs 92.5 (−2.2 ± 2.0) |

Walk-forward for the flag "8 or fewer", mid 90–98c: YES +0.00003 ± 0.00017 (n 560), NO +0.00011 ± 0.00020 (n 1,381), both +0.00002 ± 0.00012 (n 1,941). The coefficient is steady at −0.33 to −0.56 from the second fold on, and the 298 flagged test legs ran −2.7 ± 1.5 against their mid. That is z −1.8, found after about 130 looks in this pass, with no Brier gain. CLA-197 scored the continuous version at −0.00005 ± 0.00010. It becomes telemetry field S963-2 and nothing else.

### 6.4 Placed protected floors

343 placed `*PROT` YES floors (points, rebounds, assists), Dec 21–26, 4 dates. Mid is the leg's own mid in the CLA-956 extract.

| Cell | n | Hit % | Mid c | Ask c | Hit − mid |
|---|---|---|---|---|---|
| All | 343 | 82.5 | 88.0 | 88.6 | −5.5 ± 4.1 |
| Ask 96c or more | 30 | 100.0 | 96.3 | 97.1 | +3.7 |
| Ask under 96c | 313 | 80.8 | 87.2 | 87.7 | −6.4 ± 4.6 |
| Streak 6 or more | 170 | 84.7 | 89.9 | 90.4 | −5.2 ± 4.6 |
| Streak under 6 | 173 | 80.3 | 86.2 | 86.7 | −5.8 ± 4.9 |
| Under 96c, streak 6 or more | 145 | 82.1 | 88.8 | 89.3 | −6.7 ± 5.6 |
| Under 96c, streak under 6 | 168 | 79.8 | 85.8 | 86.4 | −6.1 ± 5.1 |
| 10 of last 10 | 110 | 89.1 | 90.5 | 91.0 | −1.4 ± 3.4 |
| 8 or 9 of last 10 | 163 | 81.0 | 87.7 | 88.3 | −6.7 ± 5.1 |
| 7 or fewer | 58 | 81.0 | 84.3 | 84.7 | −3.2 ± 3.9 |

- A streak of six or more does not rescue a protected floor: −5.2 against −5.8.
- The 96c price line does (30 of 30), which is the standing finding (CLA-276, CLA-808, CLA-945).
- A perfect last-10 record is the least bad streak cell (−1.4 ± 3.4), on 4 dates. It agrees in direction with S963-2 and is far from evidence.
- CLA-193 found the same on Dec 21–26 with last-10 "lights": green 87.7%, red 86.5% at a 94.1c ask [R].

**NBA conclusion.** Streak content is already in the price. It is rejected as a probability input, a ranking input and a protected-floor selector.

---

## 7. Dabble cross-check [M]

545 graded Dabble NHL legs with a position, Oct 28–Dec 26. Dabble rows carry no market probability, so only raw hit rates exist.

| Market, side, line | Defencemen | Forwards |
|---|---|---|
| Points, less, 0.5 | 9 of 18 (50.0%) | 13 of 23 (56.5%) |
| Points, less, 1.5 | fewer than 8 legs | 25 of 41 (61.0%) |
| Goals, less, 0.5 | 25 of 25 | 9 of 10 |
| Shots, less, 2.5 | 5 of 15 (33.3%) | 48 of 84 (57.1%) |

The Kalshi cell is NO 2+ points. Dabble's nearest line (under 1.5 points) has fewer than 8 defenceman legs. **Not testable.** Nothing here changes how the 16 Dabble legs are picked; slips stay at exactly 16 legs.

---

## 8. Impact on the brief's priorities

| Priority | Finding in this pass |
|---|---|
| Protected star floors | Streaks do not separate placed `*PROT` floors (−5.2 against −5.8). The 96c+ line holds, 30 of 30. No change. `*PROT` stays mandatory on every YES player prop. |
| 90%+ legs, calibration | NBA: mid calibrated within 0.7 points in every streak cell with 400+ legs. NHL: Brier of the mid 0.055–0.061 at 90c+; no feature improves it. |
| NO ceilings and right-tail breakouts | NHL NO 2+ on defencemen: 95.7% against a 93.2c ask, chance 16% under no edge. Shadow only. The standing rule against player NO ceiling traps is untouched; the tag could only order ceilings that already pass every gate. |
| Tail-total and spread boosters | No handle on the list publishes anything aimed at them. Nothing new was testable. CLA-197's result stands: NO Over 9.5 hits 93.0 / 92.7 / 92.5% across starter-probability thirds [R]. |
| Dabble 16-leg accuracy | Not testable for the position tag (section 7). Streak lights were null on Dabble NBA legs in CLA-193: green 62.5% against a builder probability of 62.4% [R]. |
| Combo multiplier efficiency | Misses per unit of ln(1/ask): defencemen 0.61 (6 misses over 9.77), forwards 0.96 (28 over 29.16). Ask pricing implies 0.96 for both. Supply is small: 138 defenceman legs over 14 dates is about 10 per slate before CLA-385's one-per-team cap, and 9 on the Dec 27 slate. That is a block inside a ticket, as CLA-385 found. |
| Pre-bet and post-mortem audit | Two additions [P §9]: a content-class test before any prop-content account is added above tier `watch`, and the twin as a stand-in whenever a vendor file used by a shadow flag is archived. |

---

## 9. Specification (shadow only) [P]

### 9.1 Feature definitions and thresholds

```
S963-1  NHL_NO2_PTS_DEFENCE          (replaces NHL_NO_PTS_LOW_IXG as the tracked form)
  universe : KXNHLPTS legs, side NO, threshold 2+
  quote    : last quote at least 30 min before start; ask >= 0.90; (ask - bid) < 0.05
  tag      : roster position is D  (ESPN or NHL roster, read before the game)
  logged   : twin_ixg60 = k_pos * 3600 * SOG / TOI over prior games (>= 8), k_D 0.06425, k_F 0.13517
             moneypuck flag where a prior-season value exists
  unknown  : no roster match, or two players share the key
  use      : none in production. In shadow, a ranking note among NO ceilings that already pass every gate.
  carried  : CLA-385 N4, at most one NHL NO points leg per team per ticket
  cap rule : if the tagged player is at the exposure cap, point to a different tagged player; never a tighter rung

S963-2  NBA_90_WEAK_L10               (telemetry field, no ranking use)
  universe : NBA points, rebounds, assists legs, either side, mid 0.90 to 0.98, width <= 0.05
  field    : l10 = hits of this exact leg in the player's last 10 prior games; weak = (l10 <= 8)
  use      : logged on the pre-bet audit row. Never blocks, never ranks.

Handle content-class test (list hygiene; applies to @jaredrblock, @ParlayScience and any later prop-content account)
  1. Map the account's content to a feature computable from box data before the game.
  2. Score it on graded legs: bucket table against the mid and the two-model walk-forward of section 3.
  3. If F - A is not below zero by 2 SE on 90%+ legs, the account is tier `watch`: posts are logged, no spec is queued.
  4. Dated claims with a line go to the CLA-287 claims ledger and are graded only when the seal allows.
```

### 9.2 Prototype

`CLA-963_scripts/cla963_shadow_tags.py` holds the twin, the position tag, the streak fields and the claim-against-mid score, plus a `--selftest` on literal rows. It reads JSONL only and writes only under `--out`. **It was not executed.** The executed reference is the `jq` in `CLA-963_scripts/README.md`.

```python
K_POS = {"D": 0.06425, "F": 0.13517}
IXG_CUT, MIN_GP, MIN_ASK, MAX_WIDTH = 0.591, 8, 0.90, 0.05

def twin_ixg60(prior_games, pos):
    """prior_games: rows dated strictly before the leg date, each with toi (seconds) and sog."""
    toi = sum(g["toi"] for g in prior_games)
    if len(prior_games) < MIN_GP or toi <= 0 or pos not in K_POS:
        return None
    return K_POS[pos] * 3600.0 * sum(g["sog"] for g in prior_games) / toi

def tag_nhl_leg(leg, pos, prior_games):
    if leg["series"] != "KXNHLPTS" or leg["side"] != "no" or leg["thr"] != 2:
        return None
    if leg["ask"] < MIN_ASK or leg["ask"] - leg["bid"] >= MAX_WIDTH:
        return None
    tw = twin_ixg60(prior_games, pos)
    return {"leg": leg["leg"], "pos": pos, "tag_defence": None if pos is None else pos == "D",
            "twin_ixg60": tw, "twin_low": None if tw is None else tw < IXG_CUT}

def streak_fields(leg, prior_stats):
    """prior_stats: the leg's stat in prior games, most recent first."""
    hits = [(v >= leg["thr"]) if leg["side"] == "yes" else (v < leg["thr"]) for v in prior_stats]
    streak = next((i for i, h in enumerate(hits) if not h), len(hits))
    l10 = sum(hits[:10]) if len(hits) >= 10 else None
    return {"streak": streak, "l10": l10,
            "claim_p": None if l10 is None else (l10 + 1) / 12.0,
            "weak_l10": None if l10 is None else l10 <= 8}
```

### 9.3 Shadow-output schema

`research/shadow/nhl_no2_pts_position_shadow.jsonl`, one row per eligible leg per slate:

| Field | Type | Meaning |
|---|---|---|
| `slate_date` | string | Pacific date of the game |
| `leg` | string | Kalshi ticker plus side |
| `player`, `team`, `pos` | string | From the roster; `pos` is D, F or null |
| `logged_at`, `start` | ISO time | Quote time and game start; `logged_at <= start − 30 min` |
| `ask`, `bid`, `mid` | number | Last eligible pre-game quote |
| `tag_defence` | true, false or null | S963-1 |
| `twin_ixg60`, `twin_low`, `prior_gp` | number, bool, int | Logged for comparison |
| `mp_ixg60_prior`, `mp_low` | number or null, bool or null | Where the prior-season file is available |
| `team_no_pts_legs_on_ticket` | int | For the CLA-385 one-per-team cap |
| `alt_players` | list | Other tagged players in the slate, for the exposure-cap rule |
| `result` | 1, 0 or null | Filled by the grader; stays null while the seal holds |
| `on_ticket` | bool | Read from the ledger, never written |

`research/shadow/handle_content_shadow.jsonl`, one row per NBA leg on the pre-bet audit:

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `leg`, `side`, `thr`, `stat` | | Leg identity |
| `mid`, `ask`, `width` | number | Pre-game quote |
| `prior_gp`, `streak`, `l10` | int | Section 6.1 |
| `claim_p`, `claim_minus_mid` | number | The streak read as a probability, and its gap to the mid |
| `weak_l10` | bool or null | S963-2 |
| `prot` | bool | Whether the series is a `*PROT` market |
| `source_handle`, `post_id` | string or null | Set when a logged post names this player and stat |
| `result` | 1, 0 or null | Filled by the grader |

### 9.4 Sealed forward test, registered now

The Dec 27 pre-game rows already on disk (outcome field empty on all 160) give the sizes:

| Dec 27, NO 2+, ask ≥ 90c, width < 5c | Legs |
|---|---|
| All eligible | 38 |
| Defencemen | 9 |
| Forwards | 22 |
| No roster match | 7 |
| Twin low | 10 |
| MoneyPuck low | 12 |

Frozen before any Dec 27+ result is opened:

- **T1.** Defencemen in the S963-1 universe on slates from Dec 27. Statistic: exact Poisson-binomial P(misses ≤ observed) at each leg's mid. One look when Blaine opens the holdout, then one look at 300 legs.
- **T2.** Defenceman minus forward gap, game-clustered.
- **T3.** S963-2: weak-record legs at 90%+, hit rate minus mid, date-clustered.
- Constants are frozen: `k_D`, `k_F`, the 0.591 cut, the 90c and 5c filters, the 30-minute quote rule.

### 9.5 Promotion criteria

**S963-1** (slates from Dec 27 only):

1. At least 300 defenceman legs over at least 20 dates and 60 players. At about 9 per slate that is about 33 slates.
2. Hit rate minus mean mid at least +2.0 points, game-clustered t at least 3.0.
3. Defenceman minus forward gap positive with t at least 2.0, and positive in at least 4 of 5 equal blocks.
4. The gap is present in both the 90–92c and the 93–95c ask bands. This pass failed that check.
5. If all hold, it is shown to Blaine as a ranking preference among eligible NO ceilings. It never becomes a probability offset and never overrides a gate.

Kill rule: after 150 defenceman legs, retire it if the hit rate is below the mean ask.

On 300 independent legs at a 92.2c mid, t of 3.0 needs a gap of 4.6 points, which is 291 or more hits (9 or fewer misses). The chance of that is 0.04% with no edge against the mid, 0.3% if the true miss rate equals the ask's 6.8%, 17% at the full-window rate of 4.3%, and 90% at the Dec 7–26 rate of 2.1%. So the test passes only if the Dec 7–26 number is the real one, which is the right bar for a cell found after the fact. Repeated players make the legs dependent, so these are rough.

**S963-2:** no promotion path as a rule. It is reported in the weekly KPI review. If 1,000 forward weak-record legs at 90%+ show hit minus mid at or below −2.0 with date-clustered t at or below −3.0, it is re-proposed as a brief of its own.

**A handle as a probability source:** unchanged from CLA-197 §9.5 (200 graded pre-game claims over 20 dates, Brier below the mid at z −2 in both halves). No account is close. The largest claims file still has five rows.

---

## 10. Multiple-testing ledger for this pass

| Family | Looks | Best result | Bar |
|---|---|---|---|
| NHL twin and position walk-forward arms | 12 | t −1.4 | t −3.0 |
| NBA streak walk-forward arms | 15 | none better by 1 SE | t −3.0 |
| NHL cells (twin, blocks, cross-table, position, price, power play) | about 56 | defencemen at 90–92c, +7.8 ± 2.8 (z 2.8) | z 3.6 |
| NBA cells (streak length, claim, record) | about 37 | weak record at 90%+, z −1.8 | z 3.6 |
| Placed `*PROT` cells | 11 | none | z 3.6 |
| **Total** | **about 131** | | Bonferroni z about 3.6 |

Nothing clears. Earlier passes on this heading logged 21 cells (CLA-197) and about 51 (CLA-385). The row file is `CLA-963_scripts/multiple_testing_ledger.jsonl`.

---

## 11. Caveats

- **Seal disclosures.** (a) `s2c_dec27.jsonl` is dated Dec 27; only its pre-game fields were read and its outcome field is empty on every row. (b) To see what @ParlayScience and @jaredrblock were mapped to, I read the top 40 lines of `research/data_arch/reports/nba_shot_science_and_trends.md`, written Dec 30. Its tables are season and last-10 aggregates that include Dec 27–29 games. No number from it is used anywhere in this report. (c) The ESPN folder holds 21 files that are not final or are dated Dec 27 or later; the extract filter drops them before any box row is read out.
- **The twin's constants** come from 127 players and use shot counts through Dec 26. No outcome is involved, but they are not walk-forward.
- **Shots, not expected goals.** The twin is shots on goal per 60 times a position constant. Play-by-play shot locations were archived, so a true as-of xG could not be built. r with the real value is 0.83.
- **Half the schedule.** The ESPN table has 317 of the season's games. Rates are unbiased; the 8-game requirement is stricter than it sounds.
- **One NHL window.** 15 dates, one season, almost all NO legs. Dec 26 is a single date on which every NHL NO cell ran above its mid.
- **Position tag found after the fact.** It was read off this pass's own split. The honest test is T1.
- **NBA panel.** Standard tracker legs only (no `*PROT` tickers) for the walk-forward; protected floors are 343 placed legs on 4 dates.
- **Handles unverified.** Web access is withheld in this runner. The six brand handles remain unverified and I do not guess their spellings.
- **Unexecuted Python.** The prototype was desk-written against the `jq` logic and not run.
- **Not rerun.** Shot-zone matchup content relies on earlier briefs' nulls.

---

## 12. Files

`research/claude_architect/reports/CLA-963_scripts/`:

| File | Rows | Content |
|---|---|---|
| `box963.jsonl` | 11,412 | NHL skater-game rows before Dec 27: event, Pacific date, team, ESPN id, name, position, TOI, power-play TOI, shots, goals, assists |
| `a963.jsonl` | 2,531 | 131 calibration rows (`kind` cal) and 2,400 leg rows (`kind` leg) with as-of sums and the MoneyPuck value where known |
| `st963.jsonl` | 9,831 | NBA legs and placed `*PROT` floors with `ng`, `streak`, `l5`, `l10` |
| `res_A4_nhl_twin_cells.json` | 1 | Section 5.2 and 5.3 cells |
| `res_A5_nhl_twin_wf.jsonl` | 4 | Twin walk-forward |
| `res_A6_nhl_position_cells.json`, `res_A7_nhl_position_tails.json` | 1 each | Section 5.4 |
| `res_A8_nhl_position_wf.jsonl` | 4 | Defenceman walk-forward with the coefficient path |
| `res_B3_nba_streak_wf.jsonl` | 4 | Streak walk-forward |
| `res_B4_nba_claim_vs_mid.json` | 1 | Claim against mid |
| `res_B5_nba_l10_le8_wf.jsonl` | 3 | Weak-record walk-forward |
| `multiple_testing_ledger.jsonl` | 5 | Section 10 |
| `README.md` | | Programs as run, with check values |
| `cla963_shadow_tags.py` | | Unexecuted prototype |
