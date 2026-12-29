# CLA-789: Walk-forward validation of CLA-749's cross-sport leg-selection rules (follow-through, pass 3)

*Claude Architect, Worker 2, Dec 28, 2026, 11:00–11:35 PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, restarted no daemons, edited no production code, ran no git commands and opened no SQLite database. Every graded outcome comes from a game on or before Dec 26, 2026; the Dec 27+ holdout stays sealed. Python was not used. Every number comes from inline `jq` over saved extracts from earlier briefs. Programs and outputs are in `CLA-789_scripts/` (the README there lists them). Personas: Devon builds (§4–§6), Maya red-teams (§8), Sora explores (§9).*

## Executive summary

CLA-749 turned CLA-721's ticket rules into a cross-sport rule set, `cla749.leg_rules.v2`:
- K3: *PROT anchors at 96¢+ with no width cap.
- K7: one leg per player, now justified by selection rather than correlation.
- K7b: no mixed-side legs on one player.
- K9 v2: at most 3 NHL PTS/AST NO legs per team.
- K14: one leg per game and series, plus a spread-NO × total-YES "middle" veto.

CLA-749 tested these rules with one pre-Dec/Dec split. This pass runs each rule as a **frozen filter** through **weekly chronological folds** (Oct 21–Dec 26; tests from Nov 9). It uses 8,072 graded placed legs with an ask, 347 placed tickets, 32,100 tracker legs with a two-sided mid, 796 placed *PROT YES legs with quote width, and 654 Dabble legs. For each rule it measures realized hit rate, hit − ask, Brier score and calibration by bucket: 90%+ legs, protected floors, NO ceilings, tail-total NO boosters and game lines. **No rule reaches the t ≥ 3 promotion bar, so nothing is promoted.**

1. **K7 (one leg per player, keep the safest rung) is the only rule with a consistent leg-level effect, and it applies to the NBA only.**
   - On 90%+ legs, the legs K7 would drop hit 2.4 pp below their ask; the legs it keeps hit 0.6 pp above. The gap is +3.0 pp (SE 1.3, t 2.3, n 891/1,640).
   - The gap appears in every ask band from 80¢ to 96¢.
   - It was positive in every test week from Nov 23 on (5 of 5), but **negative in the three weeks before** (−6.7, −1.2, −4.6 pp). So it is a regime that started in late November, not a constant.
   - By sport on 90%+ legs: NBA −2.7 vs +0.5 pp; NFL 0.0 vs −0.1 (null); NHL +3.6 vs +1.3 (wrong sign, n 21).
2. **Ticket-level replication.** Placed tickets that broke K7 or K14 had more misses than their asks implied: +2.2 pp per leg (SE 0.4, 126 tickets) vs +1.0 (SE 0.4, 221) for clean tickets. The gap held in every leg-count band. At 45 legs, a 1.2 pp per-leg gap cuts P(win) to roughly 0.55× at the same multiplier. Clean tickets won 4 times against 8.8 expected from the asks; violating tickets won 0 against 1.5.
3. **The market already prices the "safest rung" effect.** On the tracker universe, with the decision quote's mid as the baseline:
   - NBA YES floors: the safest rung per player beats the mid by +1.6 pp and other rungs miss it by −1.1 pp. NO ceilings show no gap (+0.4 vs +0.6).
   - A walk-forward offset for non-safest rungs made Brier **worse** (+0.0003, SE 0.00026).
   - So K7's placed-leg gain mostly reflects which legs the placer chose to stack, not a mispricing in the market. Use K7 as a filter, never as a probability adjustment.
4. **K3 (*PROT 96¢+ with no width cap) holds and is still unprovable.**
   - *PROT YES at 96¢+ went **98/98** (mean ask 0.975; exact 95% lower bound 0.970). The 10 legs wider than 2¢ went 10/10.
   - *PROT YES at 90–96¢ went 240/280 (0.857 vs 0.923 ask, −6.6 pp). Width does not separate that band either (≤ 2¢: 0.859; > 2¢: 0.849).
   - Keep the 96¢ floor, drop the width cap, and keep collecting forward legs.
5. **The other rules fail walk-forward or add nothing:**
   - **K9 v2** (NHL team PTS-NO cap) drops legs that *beat* their ask: +2.4 pp (SE 1.9) vs kept −0.1. The dropped legs did better in 4 of 5 test weeks. Reject it as an accuracy rule.
   - **Middle veto:** −2.9 vs +0.3 pp, but the weekly sign flips (4 of 7 weeks). Applied sequentially, its mean was −5.4 pp. 60% of the flagged legs are NCAAB. Reject for promotion and keep it in research shadow only.
   - **K14 series cap on tail-total NO:** the sign depends on the sport. In the NBA, the dropped lower-strike NOs hit 0.929 against a 0.844 ask; in NHL and NCAAB the dropped legs did worse. A learned offset made Brier worse by **t 4.1** (+0.00138, SE 0.00034). Keep K14 for exposure only, with no probability term.
   - **K7b (mixed side)** and **nested** flags add nothing beyond K7.
   - **Dabble's B3 per-game cap:** legs in games with 4+ legs on a slip calibrated at p (+0.1 pp), while the rest ran −6.5. No accuracy support for the cap; it stays a variance control.
6. **The whole rule set on 90%+ legs:**
   - Kept legs hit 0.938 at a 0.932 ask; dropped legs hit 0.913 at 0.928. The gap is +2.1 pp (t 2.0). Brier (of the ask) is 0.058 for kept legs vs 0.079 for dropped.
   - The whole gain sits at 90–96¢. At 96¢+ the dropped legs hit 98–100%, so the rules cost nothing there but add nothing either.

**Verdicts:**

| Rule | Verdict |
|---|---|
| K7 | PROMOTE-CANDIDATE kept; NBA scope; forward t ≥ 3 still needed |
| K3 | SHADOW, high priority |
| K9 v2 | REJECT as an accuracy rule (exposure seatbelt only) |
| Middle veto | REJECT for promotion (research shadow) |
| K14 | Exposure/compliance only, no offset |
| K7b | Fold into K7 |
| K15 correlation credit | Stays rejected |

---

## 1. Scope, and what this pass adds

The brief chains four earlier briefs:
- **CLA-692:** the two-sided mid is the calibrated leg probability.
- **CLA-721:** turned that into NBA/NHL ticket rules.
- **CLA-749:** tested whether those rules carry over to the 6 core sports, and rewrote them as `v2` (its §6).
- **CLA-789 (this pass):** the walk-forward validation of `v2`.

There is no earlier walk-forward pass on CLA-749 on disk. I searched the reports for "CLA-749"; the only other hit was CLA-757, a sibling brief on CLA-716. This pass does not repeat CLA-749's tests: its pair correlations, box-score panels, group all-hit tests, correlation-credit fit, pool supply and RFQ markup are all taken as given.

| CLA-749 | CLA-789 adds |
|---|---|
| One split (fit pre-Dec, test Dec) for the correlation credit only | **Weekly folds** for every rule: per-fold kept − dropped gaps, a sequential "apply if the training weeks say so" filter, and walk-forward offset Brier (§4.1, §4.2) |
| Stacked vs single hit − ask by half | Leg-level K7, K7b, K9 v2, K14 and middle flags, **by bucket** and **by ask band** (§4.1, §4.3) |
| No ticket-level test | Ticket misses vs ask expectation, split by rule violation and leg count (§4.4) |
| Stacking penalty blamed on placer selection (hypothesis) | **Tracker-universe test** against the mid: is the safest-rung effect a market mispricing or a placer artefact? (§4.5) |
| K3 width cap dropped on pool supply grounds | Placed *PROT YES hit rate by ask × width (§4.6) |
| Tail-total boosters not tested | K14 on tail-total NO, by sport and fold (§4.7) |
| Dabble pair correlation | Dabble B3 per-game cap vs calibration (§4.8) |

## 2. Data and definitions

**Inputs** (all read-only; none is a database):

| Source | What | Rows used |
|---|---|---|
| `CLA-749_scripts/u749.jsonl` | Unique graded placed legs (market × side), mean ask over the tickets that held each leg | 8,072 with an ask, NBA/NFL/NHL/NCAAB/NCAAF, Oct 21–Dec 26 |
| `CLA-461_scripts/tl3.jsonl` | Graded placed ticket-legs (`leg_grades`), with ticket id, outcome, ask and quote width `w` | 347 tickets (≥ 4 legs, every ask known, Nov 9–Dec 26); 796 unique *PROT YES legs |
| `CLA-781_scripts/g781.jsonl` | Tracker universe: decision quote (last at or before tip − 30 min), mid `m`, width `w`, class, result | NBA props 15,095, NHL props 2,400 (Dec 3–26) |
| `CLA-055_scripts/legs_graded.jsonl` | Graded Dabble slip legs with Dabble no-vig `p` | 654 legs, 41 slips, Oct 21–Dec 11 |

**Folds.** `wk = floor((game_date − 2026-10-05) / 7 days)`, giving weeks 2–11. Training uses every week before the test week. The test weeks are wk ≥ 5 (Nov 9–Dec 26) for leg tests and the same range for ticket tests.

| wk | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|
| First date | Oct 21 | Oct 28 | Nov 2 | Nov 9 | Nov 20 | Nov 23 | Nov 30 | Dec 8 | Dec 16 | Dec 21 |
| Placed legs | 84 | 369 | 335 | 757 | 375 | 938 | 948 | 1,040 | 905 | 2,321 |

**Rule flags** (each computed per game from quotes available before the game; the rule definitions were frozen in CLA-749 §6):

| Flag | Definition (placed-leg union per game) |
|---|---|
| `k7_keep` | The leg is the maximum-ask leg among all legs on that player in that game (ties broken by ticker). Player = ticker token 3. |
| `stacked` | The player has ≥ 2 legs in the game |
| `nested` | ≥ 2 legs on the same player and same stat (rungs) |
| `mixed` | The player has both YES and NO legs (K7b) |
| `k14_keep` | Game line: the maximum-ask leg per (game, series) |
| `middle` | Game line in a game holding both a full-game spread NO and a full-game total YES; the flag is on those two legs |
| `k9_keep` | NHL PTS/AST NO: rank ≤ 3 by ask within (game, team side) |

**Buckets:**

| Bucket | Legs |
|---|---|
| `b90` | ask ≥ 0.90 |
| `prot_floor` | *PROT series, YES side |
| `no_ceiling` | player prop, NO side |
| `yes_unprot` | player prop, YES side, standard series (the historical placer used these; the standing orders now forbid them) |
| `tail_total_no` | TOTAL or TEAMTOTAL series, NO side |
| `game_line` | every other non-player leg |

**Metrics:**
- `d` = mean(y − ask) in pp, with a **game-clustered** SE.
- Kept − dropped gap with SE = √(SE_k² + SE_f²). This ignores the positive within-game covariance, so the gap SE is slightly too large.
- **Walk-forward offset Brier.** For test week w, δ = mean(y − ask) over flagged training legs in the same rule × bucket (δ = 0 if fewer than 30). Then p = clip(ask + δ, 0.01, 0.995) for flagged legs and p = ask for the rest. Report ΔBrier = Brier(p) − Brier(ask), game-clustered.
- **Sequential filter.** In test week w, apply the rule only if the training-weeks gap is > 0, then score week w.

**What "walk-forward" means here.** The rule definitions came from CLA-721/749. Those briefs looked at data through Dec 26. This pass therefore tests whether a *frozen* rule is stable from fold to fold. It is not a test of a rule discovered out of sample. The only truly forward data, Dec 27 onward, is sealed (§7).

## 3. Results at a glance

| # | Test | Result | Verdict |
|---|---|---|---|
| W1 | K7, 90%+ legs, dropped vs kept (test wk 5–11) | −2.4 (1.2) vs +0.6 (0.6) pp; gap **+3.0 (1.3)**, t 2.3 | Consistent effect, below the bar |
| W1b | K7, all legs | −1.9 (0.9) vs +0.6 (0.6); gap +2.5 (1.1) | Same |
| W2 | K7 by fold (kept − dropped) | wk 4–6: −6.7, −1.2, −4.6; wk 7–11: **+3.0, +1.1, +4.3, +1.6, +2.4** | Regime from late November |
| W2b | K7 by ask band (dropped / kept) | 80–90¢ −2.2 / +1.2; 90–93¢ −2.8 / +2.5; 93–96¢ −2.2 / −0.5; 96¢+ +3.1 / −0.6 (n 35) | Not an ask-level artefact below 96¢ |
| W3 | K7 by sport, 90%+ | NBA −2.7 (1.3) / +0.5 (0.7); NFL 0.0 (3.5) / −0.1 (2.1); NHL +3.6 (4.6) / +1.3 (1.7) | NBA only |
| W4 | Walk-forward offset ΔBrier, any rule | K7 b90 +0.00001 (0.00013); stacked b90 −0.00001; nested b90 +0.00015; tail-total K14 **+0.00138 (0.00034)** | Offsets add nothing or hurt |
| W5 | Tickets: excess misses per leg (O − E)/legs | Clean +1.0 (0.4) pp, 221 tickets; violating +2.2 (0.4) pp, 126 tickets. Wins 4 vs 8.8 expected; 0 vs 1.5 | Replicates W1 at ticket level |
| W6 | Tracker: safest rung vs others, vs the mid (NBA, mid ≥ 0.85) | YES floor 90–93¢ +2.0 / −0.6; 93–96¢ +1.4 / −4.0. NO ceiling null. WF offset ΔBrier +0.0003 (0.00026) | Market prices it; filter only |
| W7 | *PROT YES by ask × width | 96¢+ **98/98** (ask 0.975, LB 0.970); wide 10/10. 90–96¢ 240/280 (−6.6 pp); ≤ 2¢ 0.859 vs > 2¢ 0.849 | K3 holds; width irrelevant |
| W8 | K9 v2 dropped vs kept | +2.4 (1.9) vs −0.1 (1.7); dropped better in 4 of 5 weeks | REJECT |
| W9 | Middle veto | −2.9 (2.2) vs +0.3 (1.6); fold signs 4 of 7; sequential −5.4 | REJECT for promotion |
| W10 | K14 on tail-total NO, by sport | NBA dropped 0.929 vs 0.844 ask (n 70); NHL 0.773 vs 0.796; NCAAB 0.795 vs 0.846 | Sport-heterogeneous; no rule |
| W11 | Whole v2 set, 90%+ legs | Kept 0.938 / 0.932 ask; dropped 0.913 / 0.928; Brier 0.058 vs 0.079 | Gain at 90–96¢ only |
| W12 | Dabble B3 | 4+ legs per game +0.1 pp vs ≤ 3 −6.5 pp | No accuracy basis |

## 4. Detail

### 4.1 Rule × bucket, test weeks 5–11 (`w1_rule_bucket_wf.jsonl`)

`d` = hit − ask in pp (game-clustered SE). The gap is kept − dropped. ΔBrier is the walk-forward offset test.

| Rule | Bucket | Dropped n | Dropped hit / ask | Dropped d | Kept n | Kept hit / ask | Kept d | Gap (SE) | WF ΔBrier (SE) |
|---|---|---|---|---|---|---|---|---|---|
| K7 | all | 2,766 | 0.831 / 0.850 | −1.9 (0.9) | 3,061 | 0.886 / 0.880 | +0.6 (0.6) | **+2.5 (1.1)** | +0.00014 (0.00012) |
| K7 | 90%+ | 891 | 0.897 / 0.921 | −2.4 (1.2) | 1,640 | 0.942 / 0.936 | +0.6 (0.6) | **+3.0 (1.3)** | +0.00001 (0.00013) |
| K7 | *PROT floor | 526 | 0.808 / 0.866 | −5.8 (2.3) | 260 | 0.869 / 0.925 | −5.6 (2.1) | +0.2 (3.1) | 0 (no training legs) |
| K7 | NO ceiling | 1,490 | 0.854 / 0.859 | −0.4 (1.1) | 2,133 | 0.893 / 0.883 | +1.0 (0.8) | +1.4 (1.4) | +0.00005 (0.00010) |
| K7 | YES unprot. | 750 | 0.801 / 0.821 | −1.9 (1.7) | 668 | 0.873 / 0.855 | +1.8 (1.1) | +3.7 (2.0) | +0.00062 (0.00063) |
| stacked | 90%+ | 1,934 | 0.921 / 0.931 | −1.0 (0.7) | 597 | 0.941 / 0.929 | +1.3 (1.0) | +2.3 (1.2) | −0.00001 (0.00006) |
| nested | 90%+ | 632 | 0.929 / 0.933 | −0.4 (1.1) | 1,899 | 0.925 / 0.930 | −0.5 (0.6) | −0.1 (1.3) | +0.00015 (0.00013) |
| nested | *PROT floor | 331 | 0.807 / 0.884 | −7.7 (2.8) | 455 | 0.844 / 0.887 | −4.3 (1.9) | +3.4 (3.4) | 0 |
| mixed (K7b) | 90%+ | 1,049 | 0.918 / 0.931 | −1.3 (0.9) | 1,482 | 0.932 / 0.931 | +0.1 (0.7) | +1.4 (1.1) | +0.00010 (0.00008) |
| mixed (K7b) | *PROT floor | 430 | 0.814 / 0.887 | −7.3 (2.4) | 356 | 0.846 / 0.883 | −3.8 (2.0) | +3.5 (3.1) | 0 |
| K14 | game line | 499 | 0.770 / 0.805 | −3.6 (2.5) | 651 | 0.859 / 0.853 | +0.6 (1.4) | +4.2 (2.9) | +0.00045 (0.00066) |
| K14 | tail-total NO | 132 | 0.879 / 0.837 | +4.2 (3.0) | 165 | 0.861 / 0.880 | −1.9 (2.7) | **−6.1 (4.0)** | **+0.00138 (0.00034)** |
| K14 | 90%+ | 79 | 0.924 / 0.915 | +0.9 (3.0) | 340 | 0.915 / 0.927 | −1.2 (1.5) | −2.1 (3.4) | +0.00008 (0.00031) |
| K9 v2 | NHL PTS/AST NO | 364 | 0.849 / 0.825 | **+2.4 (1.9)** | 520 | 0.871 / 0.872 | −0.1 (1.7) | −2.5 (2.5) | +0.00013 (0.00077) |
| K9 v2 | 90%+ | 60 | 0.950 / 0.914 | +3.6 (2.7) | 198 | 0.939 / 0.923 | +1.6 (2.2) | −2.0 (3.5) | −0.00016 (0.00023) |
| middle | game line | 538 | 0.820 / 0.848 | −2.9 (2.2) | 612 | 0.820 / 0.818 | +0.2 (2.1) | +3.1 (3.0) | +0.00042 (0.00037) |
| middle | 90%+ | 162 | 0.895 / 0.925 | −3.0 (2.6) | 257 | 0.930 / 0.924 | +0.6 (1.7) | +3.6 (3.1) | −0.00002 (0.00023) |

Reading:
- **No offset helps.** A rule may sort legs, but a rule-specific probability offset never beat the ask out of sample. The tail-total case got significantly worse, because the δ learned in earlier weeks had the opposite sign to the next week's.
- **K7 on *PROT floors is flat (+0.2).** *PROT floors are bad wherever they are under 96¢ (−5.6 to −5.8 pp), stacked or not. The K3 floor, not K7, carries the *PROT result (§4.6).
- The *PROT offset ΔBrier shows 0 because 778 of the 796 placed *PROT legs are in week 11 (Dec 21–26), so no training week had 30 flagged *PROT legs.

### 4.2 Fold stability and the sequential filter (`w2_fold_and_askbin.jsonl`, `w6_sequential_filter_wf.jsonl`)

Kept − dropped gap in pp by test week. "Train" is the gap over all earlier weeks.

| Rule | wk 4 | wk 5 | wk 6 | wk 7 | wk 8 | wk 9 | wk 10 | wk 11 | Weeks applied (train > 0) | Applied mean |
|---|---|---|---|---|---|---|---|---|---|---|
| K7 test | −6.7 | −1.2 | −4.6 | **+3.0** | **+1.1** | **+4.3** | **+1.6** | **+2.4** | 2 (wk 10–11) | +2.0 |
| K7 train | −5.1 | −5.5 | −3.2 | −3.1 | −0.7 | −0.3 | +0.9 | +1.0 | | |
| mixed test | — | — | +0.5 | −3.7 | +0.8 | −0.5 | −0.1 | +1.3 | 0 | — |
| middle test | — | +2.3 | +1.3 | −2.9 | −4.9 | +14.6 | −17.1 | +3.8 | 3 | **−5.4** |
| K14 test | −3.8 | −1.4 | +12.4 | +8.6 | −3.2 | +7.4 | +11.3 | −1.4 | 2 | +4.9 |
| K9 v2 test | — | — | — | −4.8 | −4.8 | −0.9 | +20.2 | +0.4 | 0 | — |

- **K7 is a regime.** In October and early November, the legs K7 would drop hit *better* than the kept legs. From Nov 23 on, every week favours K7. A sequential learner only switches the rule on at week 10. It was right both weeks it applied (+1.6, +2.4), but that is 2 of 2, and a tally that short is weak evidence.
  - The likely cause is the placer itself. Stacked legs were 17–45% of a week's legs in weeks 4–8. They rose to 52–75% in weeks 9–11 (540/1,040, 607/905, 1,742/2,321). With that much stacking, the extra legs are the less liquid rungs. The turn at week 7 (45% stacked) comes before the big rise, so stacked share alone does not explain the regime (§9).
  - If the placer's behaviour changes, the K7 penalty may vanish. That is why K7 should be kept as a filter (it costs no accuracy) and never converted into a probability offset.
- **The middle veto is not stable.** It flips sign in 3 of the 7 test weeks, swinging between +14.6 and −17.1, and the sequential filter lost (−5.4).
- **K9 v2 is wrong-signed in 4 of 5 weeks.** It drops the lowest-ask PTS-NO legs on a team, and those legs beat their asks.

### 4.3 Ask-band strata (K7 and stacked)

Dropped d / kept d in pp (test weeks 5–11):

| Ask band | K7 dropped (n) | K7 kept (n) | Stacked (n) | Single (n) |
|---|---|---|---|---|
| < 80¢ | +0.1 (492) | −1.4 (358) | +0.6 (535) | −2.5 (315) |
| 80–90¢ | −2.2 (1,383) | +1.2 (1,063) | −1.9 (1,654) | +1.8 (792) |
| 90–93¢ | **−2.8** (597) | **+2.5** (600) | −1.4 (905) | +3.9 (292) |
| 93–96¢ | −2.2 (259) | −0.5 (683) | −1.0 (725) | −0.8 (217) |
| 96¢+ | +3.1 (35) | −0.6 (357) | +0.4 (304) | −2.5 (88) |

From 80¢ to 96¢ the dropped legs are 1.7–5.3 pp worse within the same ask band. So the K7 gap is not the general "low asks are rich" effect. Below 80¢ and at 96¢+ the sign reverses, though the 96¢+ cell has n 35. **K7's accuracy value lives in the 80–96¢ band.** At 96¢+ it is an exposure rule only.

### 4.4 Ticket level (`w4_ticket_violation.json`, `w4b_ticket_oe_strata.json`)

These are placed tickets with ≥ 4 legs, every ask known, Nov 9–Dec 26.
- O = observed misses. E = Σ(1 − ask). Excess = (O − E) / legs, with a ticket-level SE.
- A ticket is "violating" if it holds ≥ 2 legs on one player in one game, or ≥ 2 legs in one (game, series).

| Group | Tickets | Mean legs | O | E | O/E | Excess pp per leg (SE) | Wins / Σ Π ask |
|---|---|---|---|---|---|---|---|
| Clean | 221 | 31.8 | 1,101 | 1,028.9 | 1.070 | +1.0 (0.4) | 4 / 8.79 |
| Violating (≤ 20% extra legs) | 66 | 46.2 | 416 | 354.0 | 1.175 | — | 0 / 1.00 |
| Violating (> 20%) | 60 | 51.9 | 422 | 347.7 | 1.214 | — | 0 / 0.51 |
| **All violating** | 126 | — | 838 | 701.7 | 1.194 | **+2.2 (0.4)** | 0 / 1.51 |

By leg count, clean vs violating excess:
- < 30 legs: +0.8 vs +2.8;
- 30–44 legs: +1.7 vs +3.0;
- 45+ legs: +0.6 vs +1.9.

Violating tickets are worse in every band, so leg count does not explain the gap. By week, violators were worse in weeks 6, 7, 8, 10 and 11 and better in weeks 5 and 9. Every week has small n except week 11 (69 violating tickets, +3.3 pp per leg vs +1.1 clean).

Effect on a 100× ticket: at 45 legs, +1.2 pp more misses per leg multiplies P(all hit) by about (1 − 0.012/0.93)^45 ≈ 0.56. The gap SE is about 0.57 pp (t 2.1), so this factor is a point estimate with a wide band.

### 4.5 Tracker universe: is the safest-rung effect a market mispricing? (`w3_tracker_safest.json`)

On the tracker, every listed NBA prop leg with a decision quote and mid ≥ 0.85 was graded. Here "safest" means the maximum-mid leg for that player in that game. Nearly every NBA player has 7+ listed legs (3,468 of 3,667 legs at mid ≥ 0.90), so "how many lines a player has" cannot be tested; only "safest vs other rung" can.

| Class / mid band | Safest n | Safest d vs mid (SE) | Other n | Other d vs mid (SE) |
|---|---|---|---|---|
| YES floor 85–90¢ | 19 | +6.7 (5.2) | 1,093 | +1.7 (1.0) |
| YES floor 90–93¢ | 117 | +2.0 (2.1) | 501 | −0.6 (1.5) |
| YES floor 93–96¢ | 139 | +1.4 (1.7) | 101 | **−4.0 (2.9)** |
| YES floor 96¢+ | 53 | +1.4 (1.9) | 9 | +3.7 |
| NO ceiling 85–90¢ | 59 | −3.3 (4.2) | 1,956 | +0.8 (0.7) |
| NO ceiling 90–93¢ | 230 | +1.5 (1.6) | 1,123 | +1.4 (0.8) |
| NO ceiling 93–96¢ | 485 | +0.6 (1.0) | 418 | −1.4 (1.2) |
| NO ceiling 96¢+ | 414 | −0.6 (0.9) | 77 | −0.2 (2.2) |

- YES floors show a safest-rung lean of 2–5 pp at 90–96¢, positive on 9 of 15 dates. NO ceilings show none.
- The walk-forward offset (non-safest YES floors, δ from prior dates) made Brier worse: +0.0003 (SE 0.00026, n 1,725).
- Conclusion: against the mid, the effect is small, YES-floor-only and not usable as a probability adjustment. The 3 pp K7 gap on placed legs, measured against the **ask**, is mostly the placer's selection plus the ask's half-spread on the less liquid rungs. That supports K7 as a *filter*, which removes those legs, and rejects any K7-based probability term. Standing orders already require *PROT on YES props. The tracker's standard YES floors are used here only as a mechanism check.

### 4.6 *PROT YES floors and K3 (`prot789.jsonl`)

There are 796 unique placed *PROT YES legs (NBA 712, NFL 84). 778 of them are from Dec 21–26. Width `w` comes from `leg_grades` (known for about 60%).

| Ask band | Width ≤ 2¢ | 3–4¢ | 5¢+ | Unknown | Total hit / n | Mean ask | d (pp) |
|---|---|---|---|---|---|---|---|
| < 90¢ | 115/149 | 29/32 | 4/4 | 170/233 | 318/418 | 0.834 | −7.3 |
| 90–94¢ | 113/132 | 28/32 | 5/8 | 38/45 | 184/217 | 0.917 | −6.9 |
| 94–95¢ | 33/38 | 9/10 | 3/3 | 11/12 | 56/63 | 0.944 | −5.5 |
| 96¢ | 8/8 | — | — | 20/20 | 28/28 | 0.960 | +4.0 |
| 97¢+ | 23/23 | 9/9 | 1/1 | 37/37 | 70/70 | 0.980 | +2.0 |

- **96¢+: 98/98** at a mean ask of 0.975. The exact one-sided 95% lower bound is 0.970, so the result is consistent with the ask but does not prove the legs beat it.
  - By date: Nov 27 2/2, Dec 21 8/8, Dec 23 33/33, Dec 25 8/8, Dec 26 47/47.
  - The 10 wide legs (> 2¢) went 10/10.
- **90–96¢: 240/280 = 0.857** at 0.923. Width ≤ 2¢ went 146/170 (0.859) and > 2¢ went 45/53 (0.849). Width does not rescue sub-96¢ *PROT.
- This agrees with CLA-695 (*PROT < 96¢ −6.9 pp) and CLA-781 (94¢ 45/50, 95¢ 23/26, 96¢+ 85/85). This pass adds 13 legs over CLA-781's 96¢+ count, plus the width split.

### 4.7 Tail-total NO boosters (K14 within series)

| Sport | Dropped (lower strike in same series) n, hit / ask | Kept (safest strike) n, hit / ask |
|---|---|---|
| NBA | 70, **0.929 / 0.844** | 54, 0.852 / 0.862 |
| NHL | 22, 0.773 / 0.796 | 54, 0.833 / 0.861 |
| NCAAB (research only) | 39, 0.795 / 0.846 | 55, 0.855 / 0.903 |
| NFL | 5, 1.000 / 0.835 | 3, 1.000 / 0.897 |

At 90%+ the placed tail-total NOs were:
- NBA total 17/17 and team total 11/11;
- NHL total 20/21;
- NCAAB total 38/45 (0.844 at a 0.918 ask: the NCAAB failure CLA-544 found);
- NFL 2/2 and NCAAF 1/1.

The K14 gap flips by sport, and by week (wk 5 +, 6 −, 9 +, 10 −, 11 +). So K14 cannot be used as an accuracy rule on boosters. Per-booster selection stays with the goalie/xG/referee filters and the per-sport σ rungs (CLA-550). K14 remains an exposure rule: one leg per series per game.

### 4.8 Dabble (B3 per-game cap)

There are 654 graded legs in 41 slips (Oct 21–Dec 11). Only 2 legs repeated a player within a slip, so no K7 analog can be tested.

| Legs on the slip from the same game | n | Hit | Dabble p | d (pp) |
|---|---|---|---|---|
| ≤ 3 | 531 | 0.597 | 0.662 | −6.5 |
| 4+ | 123 | 0.618 | 0.617 | +0.1 |

By league: NBA −3.9 (321), NHL −6.8 (293), NFL −5.6 (40). The −5 to −6 pp overall level was already known (CLA-112/552: Dabble no-vig overstates). B3 has no accuracy basis. Keep it as variance control on the 16-leg all-or-nothing slip.

### 4.9 Whole `v2` rule set on 90%+ legs (`w5_v2_ruleset_calibration.json`)

A leg is "dropped by v2" if any of these flags is set: not `k7_keep`, not `k14_keep`, `middle`, or `mixed` on a player leg.

| Ask band | Kept n | Kept hit / ask | Kept Brier | Dropped n | Dropped hit / ask | Dropped Brier |
|---|---|---|---|---|---|---|
| 90–93¢ | 572 | **0.934** / 0.911 | 0.0625 | 849 | 0.893 / 0.911 | 0.0961 |
| 93–96¢ | 553 | 0.935 / 0.939 | 0.0607 | 559 | 0.919 / 0.938 | 0.0741 |
| 96–98¢ | 175 | 0.949 / 0.965 | 0.0491 | 102 | 0.980 / 0.965 | 0.0197 |
| 98¢+ | 60 | 0.983 / 0.985 | 0.0166 | 80 | 1.000 / 0.985 | 0.0003 |
| **All 90%+** | 1,360 | **0.938** / 0.932 | **0.0580** | 1,590 | 0.913 / 0.928 | 0.0786 |

By bucket, at 90%+ (kept d / dropped d):

| Bucket | Kept d (n) | Dropped d (n) |
|---|---|---|
| Game line | +1.6 (126) | −2.8 (192) |
| NO ceiling | +0.7 (829) | 0.0 (799) |
| *PROT floor | −1.0 (104) | −5.5 (274) |
| Tail-total NO | −2.1 (82) | +8.9 (16) |
| YES unprotected | +1.2 (219) | −1.5 (309) |

The rule set lifts 90–96¢ legs by 1.6–4.1 pp. It removes nothing harmful at 96¢+: the legs it drops there hit 98–100%.

## 5. Per-sport transfer, after walk-forward

| Sport | K7 | K3 | K9 v2 | K14 / middle | Status after this pass |
|---|---|---|---|---|---|
| **NBA** | Accuracy filter, 80–96¢ (−2.7 vs +0.5 at 90%+). Regime since Nov 23. | 96¢+ *PROT 90/90 (NFL 8/8), width irrelevant | n/a | Tail-total NO: dropped lower strikes beat the ask (+8.5 pp, n 70). Do not apply K14 as a selector. | K7 PROMOTE-CANDIDATE; K3 SHADOW |
| **NFL** | Null (0.0 vs −0.1, n 51/177). Exposure only (the CLA-749 K13 pass-game entity stays a ledger tag). | 96¢+ 7/7 | n/a | Too few legs (n 8 tail-total) | Exposure tags only |
| **NHL** | Wrong sign, n 21. Exposure only. | No *PROT props in the pools | **Reject**: drops legs that beat the ask (+2.4) | Tail-total NO 20/21 at 90%+; K14 neutral | K9 removed as an accuracy rule |
| **NCAAB** | n/a (game lines only) | n/a | n/a | Middle flags concentrated here (324 of 538); fold-unstable. Live NCAAB stays excluded. | Research shadow |
| **NCAAF** | No priced player legs | — | — | 34 game lines with an ask; untestable | Frozen spec (CLA-749 §5) |
| **MLB** | Off-season, no priced legs | — | — | — | Frozen spec for Opening Day 2027 |

## 6. Rules `cla789.leg_rules.v3` (Devon), as amendments to CLA-749 v2

Standing orders override everything here:
- Protected Picks on every Kalshi ticket.
- `*PROT` on every YES player prop.
- No NCAAB on live tickets; core 6 sports only.
- Dabble slips are exactly 16 legs.
- If a safer rung is at its cap, switch player rather than take a tighter rung.

| # | v2 (CLA-749) | v3 (this pass) | Type | Status |
|---|---|---|---|---|
| K3 | *PROT YES ask ≥ 96¢, no width cap | Unchanged. Log width; never block on width. | BLOCK under 96¢ | SHADOW, high priority (98/98, forward needed) |
| K7 | One leg per player, all sports (selection + exposure) | One leg per player. **Keep the maximum-mid rung.** In the NBA, at 80–96¢, it is an accuracy filter. Elsewhere, and at 96¢+, it is an exposure rule. No probability term ever. | BLOCK → switch player | PROMOTE-CANDIDATE (unchanged); regime monitor added (§6.3) |
| K7b | No mixed-side legs on one player or entity | Folded into K7 for players (a K7-compliant ticket cannot hold mixed sides). Kept only for the NFL pass-game entity ledger. | — | Redundant |
| K9 | ≤ 3 NHL PTS/AST NO per team (exposure) | **Removed as a selection rule.** If Blaine wants a seatbelt, cap team PTS/AST NO *stake share* in the wave exposure ledger, not the leg count on a ticket. | Ledger only | REJECTED as accuracy |
| K14 | One leg per (game, series); middle veto | Series cap kept as exposure and compliance (CLA-705). **No accuracy claim and no offset.** Middle veto stays research shadow only. | BLOCK (exposure) | Middle REJECTED for promotion |
| K15 | No correlation credit | Unchanged; also **no rule-specific offset of any kind** (§4.1 W4) | — | REJECTED |
| B3 | ≤ 3 legs per game on Dabble | Unchanged as variance control; no accuracy basis (§4.8) | — | Unchanged |

### 6.1 Feature definitions (exact)

```
player(t)       = t.split("-")[2]  if len(t.split("-")) >= 4  else None
game(t)         = t.split("-")[1]
stat(series)    = series.replace("PROT", "")
mid             = (bid + ask) / 2            # decision quote, last at or before tip - 30 min
width_c         = round(100 * (ask - bid))
k7_keep(leg)    = leg is argmax over legs L with player(L) == player(leg) and game(L) == game(leg)
                  of (mid, then ticker ascending)     # placed-leg replay used ask; live uses mid
k14_keep(leg)   = same argmax over non-player legs sharing (game, stat(series))
band(leg)       = "80-96" if 0.80 <= mid < 0.96 else ("96+" if mid >= 0.96 else "<80")
k7_accuracy     = sport == "NBA" and band == "80-96"   # where K7 changes expected hit rate
k3_pass         = not (series has PROT and side == "yes") or ask >= 0.96
```

### 6.2 Prototype (Python, unexecuted; mirrors the jq used here)

```python
import math
from collections import defaultdict

def player(t):
    p = t.split("-")
    return p[2] if len(p) >= 4 else None

def game(t):
    return t.split("-")[1]

def stat(series):
    return series.replace("PROT", "")

def lint_v3(legs, sport_of):
    """legs: dicts with ticker, series, side, bid, ask. Returns (keep, drops, notes)."""
    for L in legs:
        L["mid"] = (L["bid"] + L["ask"]) / 2.0
    by_player, by_series = defaultdict(list), defaultdict(list)
    drops, notes = [], []
    for L in legs:
        if "PROT" in L["series"] and L["side"] == "yes" and L["ask"] < 0.96:
            drops.append((L["ticker"], "K3_PROT_UNDER_96"))
            continue
        pk = player(L["ticker"])
        if pk:
            by_player[(game(L["ticker"]), pk)].append(L)
        else:
            by_series[(game(L["ticker"]), stat(L["series"]))].append(L)
    keep = []
    for key, group in by_player.items():
        group.sort(key=lambda x: (-x["mid"], x["ticker"]))
        keep.append(group[0])
        for x in group[1:]:
            reason = "K7_ACCURACY" if (sport_of(x) == "NBA" and 0.80 <= x["mid"] < 0.96) else "K7_EXPOSURE"
            drops.append((x["ticker"], reason))
        if len(group) > 1:
            notes.append(("SWITCH_PLAYER_NEEDED", key, len(group) - 1))
    for key, group in by_series.items():
        group.sort(key=lambda x: (-x["mid"], x["ticker"]))
        keep.append(group[0])
        drops.extend((x["ticker"], "K14_EXPOSURE") for x in group[1:])
    return keep, drops, notes

def ticket_summary(keep):
    s_mid = sum(math.log(L["mid"]) for L in keep)
    s_ask = sum(math.log(L["ask"]) for L in keep)
    return {"n_legs": len(keep), "kappa": s_mid / s_ask,
            "p_win_mid": math.exp(s_mid), "exp_misses": sum(1 - L["mid"] for L in keep)}
```

### 6.3 Regime monitor (the K7 sign flip is the main risk)

Run once per settled week, zero Grok, from `leg_grades` rows:

```python
def k7_week_gap(rows, week):
    """rows: unique graded legs with wk, a (ask), y, k7_keep, pl, sport. Returns gap in pp and SE."""
    W = [r for r in rows if r["wk"] == week and r["pl"] and r["sport"] == "NBA" and 0.80 <= r["a"] < 0.96]
    k = [r["y"] - r["a"] for r in W if r["k7_keep"]]
    f = [r["y"] - r["a"] for r in W if not r["k7_keep"]]
    if len(k) < 30 or len(f) < 30:
        return None
    mk, mf = sum(k) / len(k), sum(f) / len(f)
    se = math.sqrt(sum((x - mk) ** 2 for x in k) / len(k) ** 2 + sum((x - mf) ** 2 for x in f) / len(f) ** 2)
    return {"week": week, "gap_pp": 100 * (mk - mf), "se_pp": 100 * se, "n_keep": len(k), "n_drop": len(f)}
# Alert: two consecutive weeks with gap_pp < 0, or a cumulative CUSUM of -gap_pp/se_pp > 4.
```

The naive SE here is not clustered; the reported tables use game-clustered SEs.

### 6.4 Shadow output schema (`cla789.rule_wf_monitor.v1`)

One row per settled week per rule, plus one per dry-run ticket:

```json
{"schema":"cla789.rule_wf_monitor.v1","row":"week","week_start":"2026-12-28","rule":"K7",
 "sport":"NBA","band":"80-96","n_keep":412,"n_drop":388,
 "keep_hit":0.912,"keep_ask":0.894,"drop_hit":0.861,"drop_ask":0.887,
 "gap_pp":2.9,"gap_se_pp":1.4,"cum_gap_pp":2.6,"cum_t":2.4,"regime_alert":false,
 "offset_dbrier":null}
```

```json
{"schema":"cla789.rule_wf_monitor.v1","row":"ticket","ticket_label":"D29_…","slate":"2026-12-29",
 "n_legs":47,"k3_drops":0,"k7_accuracy_drops":3,"k7_exposure_drops":1,"k14_drops":1,
 "switch_player_needed":4,"prot_yes_min_ask":0.96,"prot_yes_max_width_c":5,
 "kappa":1.07,"p_win_mid":0.0091,"exp_misses":4.4,
 "postmortem":{"misses":null,"excess_pp_per_leg":null,"violating":false}}
```

## 7. Promotion criteria

Forward data means games from Dec 27, 2026 on. Those stay sealed for research until the holdout plan opens them. Every version counts in the multiple-testing ledger. Paper-test on single contracts first. Nothing goes live without Blaine's yes.

| Item | Verdict now | Forward bar |
|---|---|---|
| K7 (NBA, 80–96¢, keep max mid) | PROMOTE-CANDIDATE, not promoted (t 2.3; regime-dependent) | Forward kept − dropped gap with game-clustered t ≥ 3 over ≥ 1,500 dropped legs. No week with gap < −2 SE. Ticket excess-miss gap (violating − clean) > 0 over ≥ 100 forward tickets. |
| K3 (*PROT YES ≥ 96¢, no width cap) | SHADOW, high priority | ≥ 200 forward unique 96¢+ *PROT legs with hit ≥ ask, and the exact 95% lower bound ≥ the mean ask − 1 pp. ≥ 30 of them wider than 2¢, hitting ≥ their ask. |
| K9 v2 | REJECTED as accuracy | Re-open only if ≥ 150 forward team groups show dropped-leg d < kept d at t ≥ 3 |
| Middle veto | REJECTED for promotion (research shadow) | Moot while NCAAB is excluded. NFL/NCAAF analog: ≥ 100 forward spread × total pairs, t ≥ 3 |
| K14 as accuracy | REJECTED | Exposure rule only |
| Any rule offset or credit | REJECTED (walk-forward ΔBrier ≥ 0 everywhere; tail-total +0.00138, t 4.1) | Re-open only with a model that beats the mid on walk-forward Brier at t ≥ 3 |

Power check for K7. At a 3 pp gap with a dropped-leg SD of about 0.30 per leg and kept ≈ dropped counts, t = 3 needs about 2 × (3 × 0.30 / 0.03)² ≈ 1,800 legs per arm before game clustering. In December the placer produced 1,286 dropped legs in one week (wk 11), so at that volume about two forward weeks would suffice.

## 8. Red team (Maya)

1. **This is not out-of-sample discovery.** CLA-721 and CLA-749 shaped K7 on data overlapping these folds (CLA-749's pre-Dec/Dec split is inside my weeks 2–11). The fold-by-fold test shows *stability*, and it found instability: K7 was negative for three weeks. Only Dec 27+ data can promote.
2. **The ask is not the mid.** Placed legs carry the ask only. The ask's half-spread is wider on less liquid rungs, and K7 drops exactly those rungs. So part of the "−2.4 pp vs ask" for dropped legs is spread, not miscalibration. The tracker check against the mid (§4.5) shrinks the YES-floor gap and removes the NO-ceiling gap. **K7's benefit is real for what the placer pays (the ask). It is not a claim that the market misprices those legs.**
3. **Placer selection drives the regime.** Stacking went from 17–45% of weekly legs (weeks 4–8) to 52–75% (weeks 9–11). If the placer stops stacking, the K7 gap measured on its own picks may disappear. The rule would then cost nothing (it only removes legs), but its accuracy claim would lapse.
4. **The ticket test is confounded with date and ticket style.** 69 of 126 violating tickets are from week 11 (Dec 21–26), which also had the worst *PROT legs under 96¢. Leg-count strata hold. I did not stratify by week × *PROT share, so the ticket gap may partly reflect *PROT < 96¢ legs that K3 already removes.
5. **96¢+ dropped legs hit 98–100%.** The v2 set gives no help at 96¢+. Applying K7 there costs supply for no accuracy, which matters because CLA-749 showed supply is already binding (median 2.8×). If Blaine adopts K7, scope its accuracy claim to 80–96¢ and treat 96¢+ duplicates as an exposure choice.
6. **Multiple testing.** About 260 cells were inspected (`CLA-789_scripts/README.md`); Holm's first step needs |z| > ~3.8.
   - The only cell that clears it is the tail-total K14 offset ΔBrier (+0.00138, t 4.1). That is a *negative* finding: learned offsets hurt.
   - Every positive rule effect is at t 2.0–2.3: K7 at 90%+ t 2.3, K7 on all legs t 2.3, the ticket gap t 2.1, and the v2 set t 2.0.
7. **Duplicate counting across waves.** `u749` dedupes by (market, side), but K7's "player in game" groups cross tickets and waves. A player stacked on wave 1 and single on wave 2 counts as stacked. This matches the CLA-749 definition, but it is a union-level rule, not a per-ticket one. The ticket test (§4.4) uses per-ticket stacking and agrees in sign.

## 9. Exploration log (Sora)

Not appended to `research/alpha_scanner/EXPLORATION_LOG.md`, because this brief writes only its report.

- **Testable (contrarian, survival/hazard):** model the K7 regime as a change point in the placer's stacking share rather than in the market. Hypothesis: the weekly K7 gap is a linear function of the week's stacked share. In weeks 4–6, 17–44% of legs were stacked and the gap was negative. In weeks 9–11, 52–75% were stacked and the gap was positive. Weeks 7–8 (43–45%, positive) are the counter-case. A one-parameter fit on weeks 2–11 and a forward check on Dec 27+ (when opened) would show whether K7 should switch on only when stacked share > 50%. Send to Maya.
- **Testable (options/tail math):** in the NBA, lower-strike tail-total NO legs dropped by K14 hit 0.929 vs 0.844 ask (n 70). If book makers price the inner strikes off the outer by a fixed spacing, the inner strikes carry a σ-misspecification. Test per-sport σ rungs (CLA-550) on the inner vs outer strikes only. This is a booster-ladder question, not a K14 one.
- **Testable (game theory, mirror):** NHL K9 drops legs that beat their ask. The mirror is that the 4th+ PTS-NO legs on a team are the cheapest and least watched. A "most-ignored teammate" selector (lowest ask among teammates with a mid ≥ 0.85) on NHL points NO, scored against the mid on the tracker (2,339 NHL NO ceilings), is a zero-cost test.
- **Dead end:** rule-specific probability offsets. Every walk-forward ΔBrier was ≥ 0 within noise, or significantly worse. Rules sort legs; they do not re-price them.
- **Dead end:** Dabble B3 as an accuracy rule. Concentrated games calibrated better, not worse.

## 10. Limitations

- Placed legs carry the ask, not the mid, and their selection was not random.
- *PROT width is known for about 60% of legs; 778 of 796 *PROT legs come from one week.
- No forward data (Dec 27+ sealed). NCAAF and MLB have no priced player legs; NFL cells are small (51 dropped K7 legs at 90%+).
- The gap SE ignores within-game covariance between kept and dropped legs, so it is slightly conservative.
- Tracker "safest" is defined over listed legs (standard series). Standing orders require *PROT on YES props, so the YES-floor result is a mechanism check only.

## 11. Files (`research/claude_architect/reports/CLA-789_scripts/`)

| File | What |
|---|---|
| `x789.jsonl` | 8,072 placed legs with week fold, bucket and every rule flag (§2) |
| `w1_rule_bucket_wf.jsonl` | §4.1 rule × bucket table with walk-forward offset ΔBrier |
| `w2_fold_and_askbin.jsonl` | §4.2 per-week gaps and §4.3 ask-band strata |
| `w6_sequential_filter_wf.jsonl` | §4.2 sequential filter |
| `w3_tracker_safest.json` | §4.5 tracker safest-rung strata, dates, walk-forward |
| `prot789.jsonl` | §4.6 796 unique *PROT YES legs with ask, width, result |
| `w4_ticket_violation.json`, `w4b_ticket_oe_strata.json` | §4.4 ticket-level tests |
| `w5_v2_ruleset_calibration.json` | §4.9 whole-set calibration, K7 and middle by sport |
| `README.md` | Programs, look count |
