# CLA-476 — Failure-mode and post-mortem review: candidate X handles for the "AI & Betting Alpha" list

**Worker:** Claude Architect, worker 2. **Written:** 2026-12-27, 11:14 to about 11:45 PM PT.
**Status:** research only. No bet, RFQ, order, database, daemon or production file was touched. Python was refused in this runner, so all numbers come from inline `jq`; the Python shadow tagger is **unexecuted**.
**Data window:** placed Kalshi tickets Dec 3–26; offered NHL points legs Dec 3–21 plus the Dec 26 holdout; Dabble NHL legs Nov 28–Dec 11. No result from Dec 27 or later was opened (the holdout seal holds).
**Programs, extracts and check values:** `research/claude_architect/reports/CLA-476_scripts/README.md`.

---

## 0. Bottom line

1. **No placed-ticket failure traces back to these handles.** The section of the source audit (`research/discovery/external_models_gap_audit_2026-12-23.md`, lines 59–62) is a list of accounts to follow. It contains no hypothesis. The X scout logged four @MoneyPuckdotcom posts (Dec 24–26), and none of them had game-level content. It logged no @EvolvingHockey post. The six brands (Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit) are still unverified, and none of them was ever added to `tracked_authors.json`. No placed leg used information from any of these accounts. So the useful post-mortem question is a different one: **would the features these accounts publish have prevented our NHL misses?** (MoneyPuck publishes xG/60, GSAx and a starting-goalie model. Evolving Hockey publishes deployment such as power-play TOI.)
2. **Mostly no.** I joined 1,727 of 1,732 placed NHL player ticket-legs (147 tickets, $306.98 staked, Dec 3–26) to leak-free prior-season MoneyPuck features, power-play deployment and opposing-goalie quality. Eleven features were tested two ways: two-fold logit shifts on the ask, and ticket rescues against an exact random-drop control. None reaches the promotion bar (forward t ≥ 3.0 after multiple-testing correction).
   - Placed NHL legs as a whole were at the ask: 778 unique legs hit 85.7% against an 85.7c ask.
3. **The one consistent direction is the reverse of the obvious "fade stars" reading.**
   - Players with heavy power-play time (prior-season PP TOI ≥ 2.9 min/game) hit their NO point ceilings *more* often than the ask implied.
   - Depth players (PP TOI < 1.9) hit them *less* often.
   - On placed unique NO ceilings the slope is positive in both folds: +0.23 ± 0.16 and +0.35 ± 0.16 log-odds per SD. In the offered universe it is +0.18 ± 0.09 and +0.09 ± 0.17. Brier gains are 0.4–1.4%.
   - That is not enough to act on. It is logged as a shadow lead.
4. **The biggest placed failure cell is selection, not a feature gap.** Placed NHL points NO ceilings on low-PP players went 75/100 against an 86.1c ask (game-clustered −11.1 ± 4.6 pp, 41 games). The offered universe in the same cell was only −1.9 vs ask (−1.4 at the 2+ rung, n 553).
   - The loss is concentrated in fold A: Dec 3 alone was 9 misses in 29 legs, and the 1+ rung went 5/14 at a 70.8c ask.
   - Fold B (Dec 16–26) is −2.7 pp at 85c+, which is within noise.
   - Today's 80c+ price floor already removes the 1+ rung legs.
5. **Apparent "goalie" rescues are a reuse artifact.** "Opposing starter has a high prior-season GSAx" rescues 11 tickets against 2.26 random after current rules. All 11 are Dec 3 tickets, and they share 6 unique legs from 3 games. The unique-leg cell is flat (−0.9 and −1.9 pp by fold). The CLA-468 starting-goalie prior was already reversed.
6. **Passed winners.** The CLA-197 low-ixG NO points flag (prior-season ixG/60 < 0.591, NO, 90–98c, width < 5c) has a real but small edge:
   - Placed 15/15 at a 91.7c ask.
   - **Not placed: 187/196 at a 93.4c ask (+2.0 pp)**, including 25/25 on the Dec 26 holdout at 94.4c.
   - The comparable high-ixG legs hit 90.6 vs 92.4 (−1.8).
   - The placer took only 7% of the low-ixG legs but 13% of the high-ixG ones, so it leaned toward the worse half.
   - Lo minus hi is about +3.8 pp, z ≈ 1.8. That supports a **ranking tie-break shadow**, not a rule.
7. **Dabble 16-leg accuracy is not helped.** 198 unique Dabble NHL legs hit 63.6% against a 64.4% Dabble no-vig price. The PP and ixG bands are not monotone (+4.4 / −12.6 / +0.7). A 16-leg slip built from ~64% legs has about a 0.08% chance of all hitting. The Dabble problem is leg level (CLA-466: floor 0.92), and these features do not move it.
8. **Fixes that would actually have raised ticket hit rates** are already known from earlier briefs:
   - the 80c+ floor (removes sub-80c NO ceilings, which hit 68.1 vs 72.8);
   - a per-leg reuse cap (the Dec 3 cluster);
   - the 96c *PROT YES floor.
   
   This brief adds a recommendation of **no rule change** plus **three shadow fields** (spec in §9).

---

## 1. What the topic is, and why it is a heading-brief trap

The audit's "Candidate X handles" heading names two NHL analytics accounts and six unverified brand accounts. CLA-197 already ran the walk-forward version of this brief: the X-scout funnel produced 0 edges in 36 specs, and MoneyPuck season features on graded Kalshi NHL points legs were null on Brier. This brief runs the failure-mode version. It asks where placed NHL tickets lost, and whether the content these accounts publish would have changed the outcome.

| Handle | What it publishes | Data we hold | Placed-leg link tested here |
|---|---|---|---|
| @MoneyPuckdotcom | xG, ixG/60, GSAx, starting-goalie probability, shooting talent | MoneyPuck skater and goalie CSVs 2023–2026 (`research/freebuff_runs/ext007_work/cache/`) | ixG/60, finishing (G − ixG per game), opposing-starter GSAx/60, goalie start prior (CLA-468 `opp.p`) |
| @EvolvingHockey | xG, GAR/RAPM, deployment | none of their files; deployment proxied by MoneyPuck PP TOI and TOI per game (via `CLA-068_scripts/feat.jsonl`) | prior-season TOI/game, PP TOI/game, as-of PP points/game |
| Unabated | median-to-mean prop inversion | CLA-189 ladder inversion | covered by CLA-468 (rejected: placed rungs hit above both readings) |
| Dunks & Threes | NBA EPM | none | not testable |
| Outlier, Props.cash | L5/L10/L20 hit-rate "traffic light" | CLA-189 `legs_feat` | covered by CLA-468 (Kalshi last-10 light folds flip; Dabble red −17 pp, shadow) |
| Dimers | team-total anchoring of player points | CLA-189 `fr` | covered by CLA-197/468 (null) |
| Pikkit | copy-bet tracking | none | product feature, no leg content |

**Process finding (not a leg failure).** `research/discovery/x_research/tracked_authors.json` (last written Dec 26, 7:16 PM) still has no MoneyPuck or Evolving Hockey entry. The only "evolving" match is an unrelated AI account. The scout captured MoneyPuck four times:
- defensive pairings, Dec 24;
- standings, Dec 24;
- an AI-in-hockey link, Dec 25;
- one unlabeled post, Dec 26.

None of these reached a daily note (`2026-12-24.md`–`2026-12-26.md` contain no "moneypuck"). The two brand-word hits in `seen_posts.json` are incidental: a reply that mentions Pikkit, and the common word "outliers". So adding these handles to the list costs nothing, and the evidence below says it would add nothing to leg accuracy. Their value is the data files, which we already cache.

---

## 2. Placed NHL panel

**Source:** `CLA-457_scripts/legs457.jsonl` (placed ticket-legs, Dec 3–26), NHL rows only. That gives 2,018 ticket-legs, 861 unique legs, 147 tickets and $306.98 staked. Two of those tickets had no miss, on $4.00 of stake. NHL legs account for 284 of the 890 misses on those tickets (32%).

### 2.1 Calibration by class (unique priced legs; ask averaged over copies)

| Class | Unique legs | Hit % | Ask % | Gap (pp) | Date-clustered SE |
|---|---|---|---|---|---|
| All NHL | 778 | 85.7 | 85.7 | +0.1 | 1.2 |
| PROP_CEILING_NO | 656 | 86.1 | 86.0 | +0.1 | 1.4 |
| — KXNHLPTS NO | 398 | 83.9 | 83.6 | +0.3 | 2.0 |
| — KXNHLGOAL NO | 189 | 91.5 | 89.1 | +2.4 | 1.2 |
| — KXNHLAST NO | 69 | 84.1 | 91.3 | −7.2 | 5.3 |
| TAIL_TOTAL_NO | 43 | 90.7 | 86.2 | +4.5 | 2.3 |
| ALT_SPREAD_NO | 43 | 76.7 | 82.9 | −6.2 | 9.5 |
| TOTAL_FLOOR_YES | 23 | 87.0 | 84.6 | +2.4 | 6.6 |
| MONEYLINE_YES | 8 | 62.5 | 74.4 | −11.9 | 16.5 |

Ticket-leg view (1,838 priced copies): hit 86.1 vs ask 86.4. **NHL is not where the money was lost.** The assists NO cell is the only prop cell below the ask:
- 10 misses on 68 unique legs, where the ask implies 5.9.
- Fold A is −10.7 on 2 dates; fold B is −3.0.
- 221 ticket copies, so each miss landed on about three tickets.

### 2.2 Calibration by ask band (unique placed NO ceilings)

| Ask band | n | Misses | Ask % | Hit % | Brier |
|---|---|---|---|---|---|
| < 80c | 116 | 37 | 72.8 | 68.1 | 0.2161 |
| 80–85c | 90 | 9 | 82.4 | 90.0 | 0.0941 |
| 85–90c | 209 | 28 | 87.3 | 86.6 | 0.1156 |
| 90–95c | 211 | 13 | 92.1 | 93.8 | 0.0581 |
| 95c+ | 28 | 3 | 95.5 | 89.3 | 0.0999 |

The sub-80c NO ceilings are the worst band: −4.7 pp, and 37 of 90 NO-ceiling unique misses. They came from early-December tickets built with low floors, and today's 80c minimum (`fast_parlay_placer.py --min-price` default 0.80; Blaine's 85c+ research priority) already excludes them. The 95c+ band has 3 misses against 1.3 expected (exact binomial p ≈ 0.13), which is not a finding.

---

## 3. Feature definitions (all leak-free)

**Sources.** `mp` is the prior-season (2025-26) MoneyPuck block carried in `CLA-068_scripts/feat.jsonl`, joined on the current team plus a letters-only name. `m25` is the MoneyPuck 2025-26 skater file, situation `all`, joined on name. `c` is the current season using only games on strictly earlier dates. Opposing goalie fields come from `CLA-468_scripts/nhl468.jsonl` and MoneyPuck goalies 2025-26.

| Field | Definition | Handle analogue | Minimum sample |
|---|---|---|---|
| `ixg60` | `m25.ixg / (m25.toi/3600)` | MoneyPuck ixG/60 | 20 prior-season GP |
| `fin` | `(m25.g − m25.ixg) / m25.gp` | MoneyPuck shooting talent | 20 GP |
| `pts60` | `mp.pts / (mp.toi/3600)` | — | 20 GP |
| `toi` | `mp.toi / mp.gp / 60` (minutes per game) | Evolving Hockey deployment | 20 GP |
| `ppt` | `mp.pptoi / mp.gp / 60` (PP minutes per game) | Evolving Hockey deployment | 20 GP |
| `cppg`, `cppp`, `cspg` | current-season points, PP points, shots per game before the leg date | — | 5 GP |
| `form` | `cppg − mp.pts/mp.gp` | — | both |
| `gsax` | opposing **actual** starter `(xGoals − goals)/(icetime/3600)`, prior season | MoneyPuck GSAx/60 | 10 h ice time |
| `opp_p` | walk-forward P(opposing No.1 starts) (CLA-110/189) | MoneyPuck start model | — |

`gsax` uses the confirmed starter. It is available pre-game only after goalie confirmation (about 2.5 hours before puck drop on most slates), so it serves as the oracle bound for a starting-goalie model.

**Join quality.**
- 1,727 of 1,732 player legs matched exactly one player; all 5 failures are one assists ticker.
- 1,706 matched the same-date as-of row; 1,671 have MoneyPuck prior-season data.
- 1,819 legs have an opposing starter, and 1,588 of those have a MoneyPuck goalie row.

---

## 4. Missed legs: do these features separate placed misses?

### 4.1 Tercile cells (placed unique NO ceilings; cuts set on fold A = Dec 3–15, applied to fold B = Dec 16–26)

Gap = hit − ask in pp, with date-clustered SE. T1 is the lowest tercile and T3 the highest.

| Feature | Cuts (T1/T3) | T1 fold A | T3 fold A | T1 fold B | T2 fold B | T3 fold B |
|---|---|---|---|---|---|---|
| ixg60 | 0.671 / 0.988 | −5.6 ± 3.2 (113) | +2.1 ± 5.3 (116) | +0.9 ± 3.0 (80) | +0.3 ± 1.6 (85) | +2.7 ± 2.8 (85) |
| pts60 | 1.781 / 2.546 | −8.6 ± 4.1 (114) | −1.1 ± 6.6 (115) | −1.6 ± 2.3 (91) | +0.2 ± 4.1 (82) | +5.9 ± 4.2 (77) |
| ppt | 1.912 / 2.901 | −7.6 ± 4.7 (114) | −0.1 ± 5.5 (117) | −2.6 ± 2.0 (114) | +1.5 ± 6.2 (63) | **+7.2 ± 3.1 (73)** |
| toi | 17.25 / 19.61 | −3.5 ± 4.9 | −4.9 ± 2.2 | +2.0 ± 1.7 | −4.5 ± 3.2 | +5.6 ± 3.2 |
| cppg | 0.536 / 0.778 | −4.5 ± 3.5 | −2.1 ± 4.1 | +0.6 ± 1.9 | +1.9 ± 4.2 | +4.8 ± 3.1 |
| cppp | 0.111 / 0.261 | −2.3 ± 1.6 | −0.1 ± 4.4 | +0.1 ± 2.0 | −0.8 ± 4.9 | +7.7 ± 1.8 |
| cspg | 1.621 / 2.231 | −2.6 ± 1.6 | +1.0 ± 5.3 | +1.1 ± 1.9 | +1.9 ± 2.4 | +4.4 ± 3.1 |
| form | −0.074 / 0.101 | −5.7 ± 5.2 | +2.4 ± 4.1 | +0.5 ± 2.5 | +4.9 ± 2.1 | −1.0 ± 1.6 |
| fin | −0.015 / 0.031 | +0.7 ± 3.3 | +0.4 ± 4.7 | −2.9 ± 1.8 | +4.0 ± 1.4 | +3.0 ± 3.6 |
| gsax | −0.137 / 0.071 | +4.6 ± 4.0 | −0.9 ± 2.6 | +1.5 ± 0.5 | +7.3 ± 1.5 (12) | −1.9 ± 2.3 |
| opp_p | 0.507 / 0.664 | +1.0 ± 5.9 | +0.1 ± 3.1 | +3.7 ± 1.8 | — (0) | −0.3 ± 4.1 |

Fold A has only 2–3 slate dates per cell, so its clustered SEs are unreliable. Read the sign pattern, not the stars.

**Reading.** The "MoneyPuck says this player scores, so fade his NO ceiling" story predicts negative T3 gaps for `ixg60`, `pts60`, `ppt` and `cppp`. **The data show the reverse:**
- T3 is non-negative in fold B for every usage or production feature.
- T1 is the weakest cell in fold A for `pts60`, `ppt` and `ixg60`.
- The goalie features show no ordering, or a reversed one, which matches CLA-468.

### 4.2 Two-fold logit shift on the ask (placed unique NO ceilings)

Model: `p = sigmoid(logit(ask) + b·z)`. Here z is the standardized feature, and b is fitted by Newton steps with a ridge of 1, separately on each fold. The SE is game-clustered. Brier is cross-fold: the slope from one fold is scored on the other.

| Feature | n A / B | b on A | b on B | Brier B: ask → fit A | Brier A: ask → fit B |
|---|---|---|---|---|---|
| ixg60 | 343 / 250 | +0.316 ± 0.204 | +0.100 ± 0.239 | 0.09298 → 0.09420 | 0.13266 → 0.13180 |
| pts60 | 344 / 250 | +0.155 ± 0.200 | +0.276 ± 0.218 | 0.09298 → 0.09224 | 0.13228 → 0.13224 |
| toi | 344 / 250 | −0.154 ± 0.190 | +0.165 ± 0.266 | 0.09298 → 0.09400 | 0.13228 → 0.13353 |
| **ppt** | 344 / 250 | **+0.232 ± 0.159** | **+0.347 ± 0.163** | **0.09298 → 0.09168** | **0.13228 → 0.13169** |
| cppg | 374 / 275 | +0.080 ± 0.173 | +0.084 ± 0.238 | 0.08754 → 0.08745 | 0.12900 → 0.12895 |
| cppp | 374 / 275 | +0.020 ± 0.182 | +0.187 ± 0.208 | 0.08754 → 0.08742 | 0.12900 → 0.12937 |
| cspg | 374 / 275 | +0.108 ± 0.166 | +0.025 ± 0.232 | 0.08754 → 0.08772 | 0.12900 → 0.12889 |
| form | 343 / 249 | +0.084 ± 0.211 | −0.159 ± 0.151 | 0.09171 → 0.09220 | 0.13265 → 0.13343 |
| fin | 343 / 250 | −0.058 ± 0.160 | +0.151 ± 0.171 | 0.09298 → 0.09328 | 0.13266 → 0.13307 |
| gsax | 267 / 232 | −0.167 ± 0.239 | −0.162 ± 0.243 | 0.09538 → 0.09533 | 0.12778 → 0.12705 |
| opp_p | 376 / 257 | −0.205 ± 0.156 | +0.015 ± 0.198 | 0.09461 → 0.09550 | 0.12836 → 0.12846 |

Only `ppt` has the same sign in both folds and improves Brier on both cross-fold scores. Its inverse-variance pooled slope is about +0.29 ± 0.11 (z ≈ 2.5). With 11 features tested, the Bonferroni bar is z 2.84, and the promotion bar is forward t ≥ 3.0. **It fails both.**

### 4.3 Same test on the offered universe (selection check)

The universe is KXNHLPTS NO legs offered at 70–98c on Dec 3–21 (1,751 legs with PP TOI joined), plus the Dec 26 holdout (235 legs).

| Base | b fold A (n 1,395) | b fold B (n 356) | Brier fold B: base → fit A | Dec 26 holdout Brier: base → fit A+B |
|---|---|---|---|---|
| ask, ppt | +0.178 ± 0.093 | +0.087 ± 0.170 | 0.10333 → 0.10349 | 0.11696 → 0.11654 |
| mid, ppt | +0.143 ± 0.086 | +0.076 ± 0.158 | 0.10260 → 0.10249 | 0.11773 → 0.11746 |
| ask, pts60 | +0.055 ± 0.084 | −0.000 ± 0.155 | 0.10333 → 0.10336 | 0.11696 → 0.11668 |
| mid, pts60 | +0.033 ± 0.078 | +0.003 ± 0.149 | 0.10260 → 0.10257 | 0.11773 → 0.11758 |

Universe cells by PP band and rung (Dec 3–21):

| PP band | Rung | n | Misses | Ask | Mid | Hit |
|---|---|---|---|---|---|---|
| low (< 1.912) | 1+ | 227 | 75 | 71.5 | 69.1 | 67.0 |
| low | 2+ | 553 | 65 | 89.6 | 88.7 | 88.2 |
| mid | 2+ | 433 | 72 | 83.6 | 82.8 | 83.4 |
| high (≥ 2.901) | 2+ | 443 | 80 | 77.8 | 77.0 | 81.9 |
| high | 3+ | 174 | 23 | 89.8 | 89.1 | 86.8 |
| mid | 3+ | 58 | 7 | 91.5 | 90.8 | 87.9 |

The PP direction holds market-wide in fold A (z ≈ 1.9), fades in fold B, and moves the Dec 26 Brier by only 0.4%. The rung table shows why it is fragile:
- High-PP players beat the ask at the 2+ rung (+4.1 pp, n 443).
- They miss it at the 3+ rung (−3.0 pp, n 174).

A single linear PP tilt therefore mixes two rung effects of opposite sign. **Verdict: shadow lead only.** If it is ever re-tested, it needs a rung interaction, and it is logged that way in §9.

---

## 5. The biggest placed failure: low-PP points NO ceilings

| Cut | Unique legs | Misses | Ask | Hit | Gap (pp), game-clustered |
|---|---|---|---|---|---|
| Placed KXNHLPTS NO, PP < 1.912 | 100 (41 games, 162 copies, 39 miss copies) | 25 | 86.1 | 75.0 | −11.1 ± 4.6 |
| — 1+ rung | 14 | 9 | 70.8 | 35.7 | — |
| — 2+ rung | 86 | 16 | 88.6 | 81.4 | −7.2 |
| — at 85c+, fold A | 31 | 8 | 88.2 | 74.2 | — |
| — at 85c+, fold B | 43 | 5 | 91.1 | 88.4 | −2.7 (exact p ≈ 0.33 for ≥ 5 misses) |
| Universe, same PP band, 2+ rung | 553 | 65 | 89.6 | 88.2 | −1.4 |
| Placed KXNHLPTS NO, PP 1.912–2.901 | 123 | 16 | 83.4 | 87.0 | +3.6 |
| Placed KXNHLPTS NO, PP ≥ 2.901 | 135 | 18 | 81.9 | 86.7 | +4.8 |

Misses by date: Dec 3 9/29, Dec 4 4/10, Dec 8 3/11, Dec 16 3/15, Dec 17 2/4, Dec 21 4/20, Dec 26 0/11.

**Diagnosis (Maya's red-team read).**
- **Not a model-selection effect.** The placer's `p_engine` on these legs is the ask minus about 1.0 pp in every PP band (85.1 vs 86.1 low, 82.4 vs 83.4 mid, 80.9 vs 81.9 high). The engine never claimed an edge, so this is not CLA-460's "selection on a noisy model".
- **Not a market-wide mispricing.** The offered universe in the same cell is −1.4 pp at the 2+ rung.
- **It is three things stacked:**
  - the 1+ rung at a 70.8c ask, now excluded by the 80c floor;
  - the Dec 3 slate, now reduced by reuse caps (CLA-452 reuse gradient);
  - a fold-A cluster that does not repeat in fold B.
- **Counterfactual check:** vetoing every low-PP NO ceiling after current rules rescues 8 tickets against 5.27 for a random drop of the same size (1.5x). It also discards 537 winning ticket-legs, at a median multiplier cost of 1.49x per affected ticket. **Rejected as a veto.**

---

## 6. Two-sided ticket counterfactuals

Each veto removes NHL NO ceilings matching the flag from each placed ticket. A ticket is **rescued** if every miss it had is among the removed legs. **Random** is the exact expectation C(n−m, k−m)/C(n, k) summed over tickets. **Passed winners** are removed legs that hit; **lost mult** is the median of Π(1/ask) over a ticket's removed winners. In the "after current rules" columns, PROT YES under 96c, standard YES props and NCAAB legs are removed first (147 NHL tickets; 9 then have no miss).

| Flag | Tickets flagged | Legs removed | Misses removed | Rescued (raw) | Random (raw) | Rescued (after rules) | Random (after rules) | Passed winners | Lost mult |
|---|---|---|---|---|---|---|---|---|---|
| LOWPP (ppt < 1.912) | 97 | 621 | 84 | 1 | 1.10 | 8 | 5.27 | 537 | 1.49 |
| HIPP (ppt ≥ 2.901) | 110 | 473 | 65 | 1 | 0.81 | 5 | 6.30 | 408 | 1.46 |
| HIIXG (ixg60 ≥ 0.988) | 108 | 472 | 62 | 0 | 0.99 | 4 | 5.19 | 410 | 1.61 |
| LOWPTS60 (< 1.781) | 89 | 590 | 84 | 1 | 1.03 | 7 | 4.84 | 506 | 1.56 |
| HIGSAX (gsax ≥ 0.071) | 85 | 309 | 74 | 5 | 0.27 | **11** | **2.26** | 235 | 1.42 |
| OPP_UNSURE (opp_p < 0.507) | 98 | 707 | 66 | 1 | 1.04 | 6 | 6.20 | 641 | 2.05 |
| AST_NO (all assists NO) | 42 | 225 | 35 | 1 | 0.23 | 3 | 1.45 | 190 | 1.31 |

**HIGSAX is a reuse artifact.** All 11 rescued tickets are dated Dec 3, and their misses come from 6 unique legs in 3 games:
- CHI–NSH (Spencer Knight in goal): Bourque, O'Reilly, Marchessault 2+ points.
- DAL–SEA (Casey DeSmith): Dunn.
- WSH–EDM (Logan Thompson): McDavid 3+.

The unique-leg cells (−0.9 and −1.9 pp by fold) and the logit slopes (−0.17 in both folds, SE 0.24) show no goalie effect. Tickets that share legs are not independent trials, so ticket rescue counts must always be read beside unique-leg cells (CLA-452 trap).

**The MoneyPuck-intuitive rule fails the passed-winner test.** That rule is "drop NO ceilings on high-ixG or high-PP players". After current rules it rescues fewer tickets than random (HIIXG 4 vs 5.19; HIPP 5 vs 6.30) and discards 408–410 winning ticket-legs.

---

## 7. Passed winners: the CLA-197 low-ixG flag

The flag is KXNHLPTS NO, ask 0.90–0.98, width < 0.05, and prior-season ixG/60 < 0.591. The cut was set on Dec 3–6 in CLA-197, so Dec 7–21 and Dec 26 are out of sample for it.

| Cell | n | Misses | Hit | Ask | Games |
|---|---|---|---|---|---|
| Placed, low ixG | 15 | 0 | 100.0 | 91.7 | 11 |
| Placed, other | 55 | 5 | 90.9 | 91.2 | 25 |
| **Not placed, low ixG** | **196** | **9** | **95.4** | **93.4** | 99 |
| Not placed, other | 374 | 35 | 90.6 | 92.4 | 102 |
| Not placed, low ixG, Dec 26 holdout | 25 | 0 | 100.0 | 94.4 | 10 |

The two-sided picture:
- The placer left 196 low-ixG 90c+ NO legs on the table, about 13 per slate.
- Those legs beat their ask by 2.0 pp; the comparable high-ixG legs missed theirs by 1.8 pp.
- The placer used low-ixG legs at about half the rate of high-ixG ones.

The low-minus-high difference is about +3.8 pp with z ≈ 1.8. The Dec 26 holdout went 25/25, which happens with probability 0.944^25 ≈ 0.24 at the ask, so it is suggestive at best.

**Use:** a ranking tie-break among otherwise-equal 90c+ NO ceilings, logged in shadow, not a gate. Its ticket impact would be small. Swapping one high-ixG 90c+ NO for a low-ixG one at the same ask raises that leg's hit probability by at most about 4 pp, and the ticket's by the same factor.

---

## 8. Dabble 16-leg accuracy

**Source:** `CLA-055_scripts/legs_graded.jsonl`, NHL rows, unique by key, with the Dabble no-vig price `q`. That is 198 legs (190 joined to PP TOI) on 17 dates in 30 slips, Nov 28–Dec 11.

| Cell | n | Hit | Dabble no-vig | Gap ± SE |
|---|---|---|---|---|
| All NHL | 198 | 63.6 | 64.4 | −0.7 ± 3.4 |
| Less (under) | 134 | 63.4 | 66.3 | −2.9 ± 4.0 |
| More (over) | 64 | 64.1 | 60.3 | +3.8 ± 6.1 |
| Less, PP high | 34 | 67.6 | 63.3 | +4.4 ± 8.2 |
| Less, PP mid | 39 | 51.3 | 63.9 | −12.6 ± 7.6 |
| Less, PP low | 54 | 70.4 | 69.7 | +0.7 ± 6.1 |
| Less, ixG high | 43 | 65.1 | 64.9 | +0.2 ± 7.2 |
| Less, ixG low | 30 | 63.3 | 68.0 | −4.7 ± 8.4 |
| Less, assists | 51 | 74.5 | 75.2 | −0.7 ± 6.0 |
| Less, points | 31 | 58.1 | 66.3 | −8.2 ± 8.5 |
| Less, shots | 52 | 55.8 | 57.5 | −1.8 ± 6.8 |

None of these features sorts Dabble NHL legs, and the PP bands are not monotone. The real Dabble failure is that the NHL legs sat at about 64% hit probability. Sixteen independent legs at 0.64 all hit with probability 0.64^16 ≈ 0.0008. The CLA-466 floor of about 0.92 per leg is the binding fix. These features cannot get NHL Dabble legs there, because no PP or ixG cell reaches 0.75.

---

## 9. Implementable output

### 9.1 Decision

- **No live rule change. No promotion.** Nothing here touches `fast_parlay_placer.py`, `prewarm_pool.py` or any live model. Every change below is shadow only and needs Blaine's sign-off before any later promotion.
- Keep the existing fixes that the post-mortem confirms:
  - the 80c+ ask floor (removes sub-80c NO ceilings and the 1+ rung NO points legs);
  - Protected Picks on every ticket, with *PROT YES at 96c+ (research rule);
  - NCAAB excluded;
  - per-leg reuse caps (the Dec 3 cluster).
- Adding @MoneyPuckdotcom and @EvolvingHockey to `tracked_authors.json` is a discovery-list decision with no measured leg impact. If Grok or Blaine wants it, tag them `data_source` (season tables) rather than `signal`. Keep the six brands unverified until someone confirms the handles.

### 9.2 Shadow fields (prototype: `CLA-476_scripts/cla476_nhl_handle_shadow.py`, unexecuted)

| Field | Definition | Threshold | Purpose |
|---|---|---|---|
| `ppt_prior` | prior-season PP minutes per game (MoneyPuck `pptoi/gp/60`), ≥ 20 GP | — | deployment input |
| `ixg60_prior` | prior-season `I_F_xGoals / (icetime/3600)`, situation `all`, ≥ 20 GP | — | MoneyPuck input |
| `NHL_LOWIXG_NO90` | KXNHLPTS NO, ask 0.90–0.98, width < 0.05, `ixg60_prior < 0.591` | flag | tie-break preference among equal-ask NO ceilings |
| `NHL_PP_HI_NO` / `NHL_PP_LO_NO` | NHL NO ceiling with `ppt_prior ≥ 2.901` / `< 1.912` | flag | monitor the PP tilt by rung |
| `p_shadow` | `sigmoid(logit(mid) + 0.13·(ppt_prior − 2.142)/1.044)` | — | Brier tracking only |

Pseudocode (one pass per prewarm pool, log-only):

```
for leg in pool where ticker starts with "KXNHL" and is a player leg:
    team, initial, surname, rung = parse(ticker)            # 3+rest or 2+rest team split; LA/SJ/TB/NJ map
    mp  = prior_season_block(team, initial, surname)         # unique match or null
    sk  = moneypuck_skater(team or unique name)              # traded players: name-only fallback
    f   = {ppt_prior, ixg60_prior, pts60_prior}              # null below 20 GP
    flags = []
    if side == NO and series in (PTS, GOAL, AST) and ppt_prior known:
        flags += HI if ppt_prior >= 2.901 else LO if ppt_prior < 1.912 else []
    if series == PTS and side == NO and 0.90 <= ask <= 0.98 and width < 0.05 and ixg60_prior < 0.591:
        flags += NHL_LOWIXG_NO90
    write {schema, ts_utc, leg_ticker, side, series, team, threshold, ask, bid, mid, width,
           ppt_prior, ixg60_prior, pts60_prior, flags, logodds_shift, p_shadow, action: "log_only"}
```

### 9.3 Shadow output schema (`cla476_nhl_handle_shadow_v1`, JSONL, append-only)

| Key | Type | Note |
|---|---|---|
| `schema` | string | `cla476_nhl_handle_shadow_v1` |
| `ts_utc` | ISO string | write time; must precede the leg's start time |
| `leg_ticker`, `side`, `series`, `team`, `threshold` | string/int | from the ticker |
| `ask`, `bid`, `mid`, `width` | float | the pool quote at write time |
| `ppt_prior`, `ixg60_prior`, `pts60_prior` | float or null | prior-season only |
| `flags` | list | from §9.2 |
| `logodds_shift`, `p_shadow` | float or null | PP tilt |
| `action` | string | always `log_only` |

The grading join after settlement uses `leg_ticker` + `side` against the official result. Rows with `ts_utc` after the start time are excluded.

### 9.4 Promotion criteria (all required, then Blaine's yes)

1. At least 300 forward unique flagged legs (NO90: at least 150) on at least 15 slates after Dec 27, with no overlap with any fitted window.
2. NO90 forward hit − ask ≥ +1.5 pp, with a game-clustered **t ≥ 3.0**. The PP tilt must improve forward Brier against the mid in both rung strata (2+ and 3+) separately, with a slope t ≥ 3.0 in each.
3. A paper test on single contracts first: no change to ticket construction until the single-contract paper P&L at the ask is positive after fees on the forward set.
4. Ticket replay: the tie-break must raise the count of clean tickets above the exact random-swap control at ≥ 2x, counted on unique legs with reuse clustering.
5. The multiple-testing ledger counts all 57 versions tested here, plus every forward look. One untouched holdout of at least 5 slates is kept.

---

## 10. Devon / Maya / Sora

- **Devon (builder):** built the 1,727-leg join, the 11-feature walk-forward, the ticket replay and the shadow tagger. The best handle feature is PP deployment, and it runs the opposite way from the intuitive fade.
- **Maya (red team):**
  - HIGSAX's 11 rescues are one slate and 6 shared legs.
  - The low-PP placed failure is not repeated in the universe and is two-thirds fold A.
  - The PP tilt flips sign between the 2+ and 3+ rungs, so a single slope is mis-specified.
  - The fold-A clustered SEs rest on 2–3 dates.
  - The goalie feature uses the actual starter (oracle).
  - 57 versions were tested; nothing survives correction.
- **Sora (contrarian lead, for `research/dreamer/CONTRARIAN_BACKLOG.md` if Grok accepts it):** "Kalshi NHL point ceilings on PP1 players at the 2+ rung are priced off star reputation; the 2+ NO is underpriced (+4.1 pp, n 443) while the 3+ NO is overpriced (−3.0)." This is a rung-shape mispricing, testable forward with the schema above. Only my report and the scripts beside it were written, so nothing went into the backlog.

---

## 11. Limitations

- Placed legs come from the CLA-457 panel (Dec 3–26). Untracked fills (CLA-465: 45 tickets) are not in it.
- The offered universe covers points only (Dec 3–21 plus Dec 26). Goals and assists NO legs have no graded universe on disk here, so the assists NO gap (−7.2 pp, 68 legs) has no selection control.
- MoneyPuck 2025-26 is a full prior season. Rookies and players with fewer than 20 games carry null features (56 of 1,727 legs).
- No Evolving Hockey file was used. PP TOI comes from MoneyPuck and only proxies deployment; GAR/RAPM were not tested.
- Fold A has 5 placed NHL dates (Dec 3, 4, 8, 11, 15) and most fold-A cells draw on only 2–3 of them, so their date-clustered SEs are fragile. The game-clustered SEs (§4.2, §5) are the safer read.
- Ticket rescue counts are correlated through leg reuse; unique-leg cells carry the inference.
- Python was refused, so the prototype has not been run. The jq programs in the README are the reference.

## 12. Reproducibility

Every input path, program body and check value is in `CLA-476_scripts/README.md`. Extracts: `legs476.jsonl`, `f476.jsonl`, `univ476.jsonl`. Results: `p2`–`p8`. Ledger: `multiple_testing_ledger.jsonl`.
