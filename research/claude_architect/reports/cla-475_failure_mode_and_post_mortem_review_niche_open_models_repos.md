# CLA-475: Failure-mode and post-mortem review of the "Niche open models / repos" recipes

**Author:** Claude Architect, worker 8. **Written:** December 27, 2026, from 11:12 PM PT. **Status:** research only. No bets, no RFQs, no production edits, no daemons touched, no SQLite opened, no commit.
**Reference:** `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche open models / repos". Earlier work on the same section: CLA-196 (walk-forward validation, verdict REJECT) and CLA-286 (shadow prototype).
**Scope:** core-6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No soccer, tennis or UFC rows exist in the inputs. Every placed Kalshi leg and ticket in the panel is dated December 26 or earlier, so the December 27+ holdout stays sealed.
**Method note:** Python needed approval in this runner, so every number below comes from single-line inline `jq`. The programs and outputs are in `research/claude_architect/reports/CLA-475_scripts/`. `cla475_niche_repo_postmortem.py` is an **unexecuted** port.

---

## 1. Bottom line

1. **No recipe in this section would have saved a placed ticket.** I tested seven leg flags built from the section's repos, alone and added to the standing cuts (S1 = `*PROT` YES under 96c, NCAAB and unprotected YES). None rescued more tickets than dropping the same number of legs at random would have. Rescue ratios were 0.00 to 1.23 alone. Added to S1, each one lowered S1's ratio from 1.59 to between 1.17 and 1.52. For comparison, the existing `*PROT` 96c rule alone scores 2.94.
2. **The isotonic + EV recipe (LeSingh1 edge-nba / edge-models) hurts at every level.**
   - *Probability:* walk-forward isotonic on the model has a worse Brier score than the placement mid: 0.1125 against 0.1097 on 3,455 core-5 legs over 14 dates, date-clustered z = 2.26. It is also worse than the raw model it calibrates.
   - *Leg selection:* legs where isotonic claimed 5c+ of edge hit 74.7% against a 79.8% ask (−5.1 pp, 75 legs).
   - *Passed winners:* the raw-model version of the EV cut (model 2c or more below the ask) removes legs that hit 89.3% on tickets, the best of any flag. The isotonic version (N3) removes 2,783 winning ticket-legs to cut 439 misses.
3. **The EV/Kelly gate (OctagonAI-style) would have staked on the wrong tickets.** I checked 223 placed tickets with full quotes.
   - The product of model probabilities claimed **8.02** expected wins. The mid said 4.66, and **1** ticket won.
   - A "model EV ≥ 1" gate passes 99 tickets ($188.97 staked). It won 0 of them, against 3.52 expected at the mid (Poisson P = 0.030).
   - No placed ticket was +EV at the mid.
4. **SharpLab-style CLV is not a usable quality label on placed legs.** On 1,963 placed prop legs the last tracked quote was tight (1.68c wide), but large moves reverted.
   - Legs whose mid fell 2c+ after placement hit 87.9% against an 87.3% placement mid, which is 7.4 pp **above** the close (z 2.23).
   - Legs whose mid rose 2c+ hit 4.0 pp below the close.
   - The close has no better Brier than the ask (0.1087 against 0.1082).
   - Even as an oracle (known after the game), CLV ≤ −2c would have rescued 1 ticket against 1.34 expected at random.
5. **The thin-history flag `NEW_CATEGORY` (from CLA-196 and CLA-286) is null on placed tickets, and it cuts boosters that won.**
   - At the ticket level it rescues 43 tickets against 44.67 at random, and 42 of those "rescues" empty the whole ticket, because every cell is new on the first date.
   - At the leg level it cuts tail-total NO boosters that hit 92.8% against an 86.8% ask (83 legs, z 1.78).
6. **The only walk-forward rule that activates is the existing 96c `*PROT` floor.** On the earlier dates, none of the niche flags ever met the activation bar (n ≥ 50, −3 pp, z ≤ −2). G1 (the 96c floor) activated on December 24. Its test-date legs hit 82.4% against an 87.8% ask (−5.4 pp, z −2.05), while unflagged legs ran +1.95 pp.
7. **What this section does contribute is audit fields, not selection rules:**
   - `model_overclaim` (∏ model ÷ ∏ mid; 1.72× in aggregate) as a pre-bet audit line;
   - mid-to-mid CLV as a post-mortem column, labelled as noisy;
   - a hard lint that keeps any repo's model or Kelly EV gate out of leg selection and staking.

Verdict: **REJECT** every recipe in this section as a leg-selection, probability or staking input. Keep three audit-only fields (§7). **0 promotions** across 87 tested cells (12 families, ledger in §10).

---

## 2. What the section proposes and how each idea can fail on our tickets

| Repo (reference audit) | Recipe | Failure mode tested here | Flag(s) |
|---|---|---|---|
| LeSingh1/edge-nba, edge-models | Isotonic-calibrate the model, then pick legs with calibrated p − ask ≥ τ | (a) isotonic p is a worse probability than the mid; (b) EV picks are model errors; (c) the EV cut throws away winners | N3 `iso − ask ≤ −2c` (what the recipe cuts), N4 `iso − ask ≥ +2c` (what it picks) |
| (same, raw model) | Model-minus-ask edge, CLA-196 `MODEL_GAP_WARN` | Model disagreement upward marks model error | N1 `mdl − ask ≥ 2c` (ask ≥ 80c), N2 `≥ 5c`; mirror N7 `mdl − ask ≤ −2c` |
| xpoes123/SharpLab | CLV tracking, line shopping | CLV on Kalshi legs treated as proof of edge or as a training label | N6 `close mid − ask ≤ −2c` (post-game oracle); mid-to-mid CLV bands |
| OctagonAI kalshi-trading-bot-cli | Edge gate + half-Kelly, 5-gate risk engine | Ticket-level "model EV ≥ 1" gate stakes on tickets the market prices −EV | Ticket gate on ∏ model × fill multiplier |
| ayan-goel bot, Homerun | Shadow-fill / L2 replay | Multiplier efficiency (fill vs fair) on combos | Cited from CLA-467 pass F |
| CLA-196 shadow output | Thin-history evidence gate | Cells with few earlier placed legs | N5 `NEW_CATEGORY` (`cell_prior_n < 30`, not `*PROT`) |

Two-sided means that for every flag I report the misses it would have removed **and** the winning legs it would have thrown away, plus the exact random-drop null at the ticket level.

---

## 3. Data and method

**Placed tickets.** `CLA-467_scripts/rows467.jsonl` holds 10,953 ticket-legs on 277 placed Kalshi tickets, December 3 to 26. Ticket outcomes are in `tickets467.jsonl`: 4 won, $661.14 staked. Each row carries the placement ask `a`, placement `mid`, `mdl` = max(model_p, cal_p), outcome `y`, class, sport, game, the CLA-467 flag list G1–G9, and the copy order.
- Unique legs (one per ticker and side, first placement): 4,751 with an ask, 4,187 with a model value, and 4,201 core-5 (NCAAB excluded, since it is live-excluded).
- There are 1,648 missed ticket-legs.

**Tracked close.** `CLA-286_scripts/s4_trk_flags.jsonl` holds 26,977 tracked prop legs from December 3 to 26 with their last tracked ask and mid. It joins to 2,429 placed unique legs, which are only ceiling NO and standard YES props. No `*PROT`, game-line or booster leg has a tracked close.

**Dabble.** `CLA-055_scripts/legs_graded.jsonl` holds 315 graded legs in 20 slips (16 of them exactly 16 legs), November 28 to December 11, with the engine p and no-vig q.

**Walk-forward isotonic.** For each slate date D, the model is fit by weighted pool-adjacent-violators of `y` on `mdl`. The fit uses only placed unique legs dated before D, binned at 1c, with at least 200 training legs. Prediction is the step value of the last block at or below x. Coverage is 3,773 unique legs from December 4.

**Cell age.** `np` is the count of placed unique legs in the same `sport|class` cell on earlier dates.

**Statistics.**
- Leg z: game-clustered, Σ_g(y − ask)/sqrt(Σ_g(Σ(y − ask))²).
- Brier differences: date-clustered.
- Ticket null: exact expected rescues when the same number of legs is dropped at random, Σ C(L−m, k−m)/C(L, k).
- Walk-forward activation: a flag is active on date D only if, on earlier dates, its legs number 50 or more and ran ≤ −3 pp against the ask with z ≤ −2.

---

## 4. Results

### 4.1 Leg calibration by model gap (core-5 placed unique legs)

| `mdl − ask` | n | games | hit | ask | hit − ask (pp) | z | hit − mid (pp) |
|---|---|---|---|---|---|---|---|
| ≤ −5c | 57 | 27 | 93.0 | 93.1 | −0.16 | −0.04 | +2.01 |
| −5 to −2c | 309 | 68 | 90.0 | 91.0 | −0.98 | −0.48 | +0.48 |
| −2 to +2c | 2,756 | 158 | 86.9 | 88.3 | −1.39 | −1.65 | −0.11 |
| +2 to +5c | 414 | 108 | 84.3 | 85.4 | −1.15 | −0.55 | −0.32 |
| ≥ +5c | 187 | 61 | 78.1 | 78.6 | −0.53 | −0.15 | +0.33 |
| All core-5 | 4,201 | 174 | 86.6 | 87.6 | −1.07 | −1.56 | +0.93 |

The model gap carries no information beyond the price: every band sits within 1.4 pp of its ask and 0.5 pp of its mid, except the small ≤ −5c band. NCAAB is below its ask in all three bands (−2.6, −3.3 and −5.0 pp; 464 legs), which is the known NCAAB problem the live exclusion already handles.

### 4.2 Leg calibration by walk-forward isotonic gap (core-5)

| `iso − ask` | n | hit | ask | hit − ask (pp) | z | hit − mid (pp) |
|---|---|---|---|---|---|---|
| ≤ −5c | 483 | 84.3 | 84.1 | +0.12 | +0.06 | +1.79 |
| −5 to −2c | 1,176 | 87.7 | 90.0 | −2.35 | −1.94 | −0.95 |
| −2 to +2c | 1,440 | 87.9 | 88.8 | −0.87 | −1.00 | +0.26 |
| +2 to +5c | 282 | 84.4 | 85.5 | −1.07 | −0.51 | −0.06 |
| ≥ +5c (the recipe's picks) | 75 | 74.7 | 79.8 | **−5.12** | −0.92 | −4.26 |

The EV recipe's strongest picks were its worst legs (not significant, 30 games). Its −5 to −2c cut band is −2.35 pp, but that band is mostly `*PROT` YES under 96c (§4.7). Outside `*PROT`, N3 legs ran −0.33 pp (1,245 legs), so they were no worse than the price.

### 4.3 Brier scores (core-5 unless noted; positive z means the first score is worse)

| Comparison | n | dates | Brier 1 | Brier 2 | z |
|---|---|---|---|---|---|
| isotonic vs mid | 3,455 | 14 | 0.1125 | 0.1097 | **2.26** |
| raw model vs mid | 3,722 | 15 | 0.1123 | 0.1111 | **2.58** |
| raw model vs isotonic (same legs) | 3,456 | 14 | 0.1111 | 0.1127 | −1.24 (isotonic worse) |
| isotonic vs ask | 3,456 | 14 | 0.1127 | 0.1105 | 1.74 |
| mid vs ask | 4,010 | 17 | 0.1138 | 0.1112 | 0.81 |
| All sports: isotonic vs mid | 3,797 | 15 | 0.1170 | 0.1133 | 2.47 |

By sport, model and isotonic are both worse than the mid in NBA (z 2.32 and 2.61; 2,864 and 2,741 legs), NFL (1.09 and 1.27; 206) and NHL (0.75 and 1.38; 652 and 508). This repeats CLA-196 on a different set: CLA-196 used tracked legs; this uses legs we actually placed. Isotonic fixes the level, loses sharpness, and never beats the price.

### 4.4 Ticket counterfactuals (277 placed tickets, two-sided)

The base ticket-leg hit rate is 84.95% (1,648 misses in 10,953). "Miss enrichment" is the flagged share of misses divided by the flagged share of legs.

| Rule | legs cut | misses cut | winners cut | hit of cut legs | miss enrichment | rescued | random null | ratio | median kept multiplier of rescues | rescues ≥ 10× |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 `*PROT` YES < 96c (existing) | 1,877 | 337 | 1,540 | 82.0 | 1.19× | 26 | 8.85 | **2.94** | 2.4× | 3 |
| S1 standing (R1 + NCAAB + unprot. YES) | 4,357 | 787 | 3,570 | 81.9 | 1.20× | 49 | 30.73 | 1.59 | 3.3× | 4 |
| N1 model gap ≥ 2c | 1,346 | 188 | 1,158 | 86.0 | 0.93× | 11 | 12.42 | 0.89 | 1.6× | 1 |
| N2 model gap ≥ 5c | 395 | 57 | 338 | 85.6 | 0.96× | 1 | 2.87 | 0.35 | 1.1× | 0 |
| N3 iso − ask ≤ −2c (EV cut) | 3,222 | 439 | **2,783** | 86.4 | 0.91× | 10 | 13.07 | 0.77 | 3.1× | 2 |
| N4 iso − ask ≥ +2c (EV pick, as veto) | 1,099 | 220 | 879 | 80.0 | 1.33× | 7 | 5.70 | 1.23 | 2.7× | 0 |
| N5 `NEW_CATEGORY` | 2,235 | 421 | 1,814 | 81.2 | 1.25× | 43 (42 empty) | 44.67 | 0.96 | 2.1× | 0 |
| N6 CLV ≤ −2c (oracle) | 631 | 103 | 528 | 83.7 | 1.08× | 1 | 1.34 | 0.75 | 1.7× | 0 |
| N7 model gap ≤ −2c (mirror) | 1,018 | 109 | 909 | **89.3** | 0.71× | 0 | 0.44 | 0.00 | — | 0 |
| S1 + N1 | 5,202 | 889 | 4,313 | 82.9 | — | 56 | 47.16 | 1.19 | 2.0× | 2 |
| S1 + N2 | 4,584 | 806 | 3,778 | 82.4 | — | 50 | 35.15 | 1.42 | 2.4× | 3 |
| S1 + N3 | 6,111 | 974 | 5,137 | 84.1 | — | 70 | 59.93 | 1.17 | 2.2× | 5 |
| S1 + N4 | 4,983 | 904 | 4,079 | 81.9 | — | 57 | 41.29 | 1.38 | 2.1× | 2 |
| S1 + N5 | 5,660 | 1,017 | 4,643 | 82.0 | — | 97 (58 empty) | 76.94 | 1.26 | 2.4× | 3 |
| S1 + N6 | 4,739 | 831 | 3,908 | 82.5 | — | 50 | 32.80 | 1.52 | 3.3× | 3 |
| S1 + N7 | 4,814 | 813 | 4,001 | 83.1 | — | 50 | 36.36 | 1.38 | 3.3× | 5 |

How to read this:
- **Missed-leg side.** Only N4 and N5 enrich misses (1.33× and 1.25×), and they do it by pulling in lower-priced legs: against their own asks they are −1.9 pp (z −0.96) and +0.3 pp. Neither beats the random-drop null at the ticket level.
- **Passed-winner side.** The EV recipe's cut (N3) throws away 2,783 winning ticket-legs to remove 439 misses. Its mirror N7 (model below ask) cuts the most accurate legs in the panel (89.3%).
- **Multiplier.** Every rescue keeps a short ticket: medians of 1.1× to 3.3×, with five or fewer rescues of 10× or more under any rule. This matches CLA-456/459: fixes rescue tickets only by shortening them.

### 4.5 Walk-forward activation

| Flag | dates active (of 18) | first active | test-date flagged legs | hit | ask | hit − ask (pp) | z |
|---|---|---|---|---|---|---|---|
| G1 `*PROT` < 96c (existing) | 3 | Dec 24 | 244 | 82.4 | 87.8 | −5.40 | −2.05 |
| (G1 unflagged, same dates) | — | — | 445 | 88.3 | 86.4 | +1.95 | +1.14 |
| N1, N2, N3, N4, N5, N7 | 0 | never | — | — | — | — | — |

A forward rule-learner fed this section's flags would never have switched any of them on. It switches on only the rule we already have.

### 4.6 CLV post-mortem (SharpLab)

Placed core-5 prop legs with a tracked close: 1,963. The mean half-spread at placement is 1.13c and the mean close width is 1.68c, so the close quotes are tight.

| mid-to-mid move (close mid − placement mid) | n | games | mean move (c) | hit | placement mid | close mid | hit − placement mid (pp) | hit − close (pp) | z vs close |
|---|---|---|---|---|---|---|---|---|---|
| ≤ −2c | 99 | 34 | −6.82 | 87.9 | 87.3 | 80.5 | +0.57 | **+7.39** | 2.23 |
| −2 to −0.5c | 428 | 117 | −0.79 | 87.6 | 86.2 | 85.4 | +1.44 | +2.23 | 1.41 |
| flat | 864 | 130 | 0.00 | 86.3 | 86.6 | 86.6 | −0.28 | −0.28 | −0.25 |
| +0.5 to +2c | 461 | 118 | +0.85 | 88.3 | 86.0 | 86.9 | +2.27 | +1.42 | 0.91 |
| ≥ +2c | 111 | 42 | +6.76 | 83.8 | 81.0 | 87.8 | +2.74 | **−4.02** | −1.09 |

Brier on these legs: ask 0.1082, close 0.1087, placement mid 0.1094.

CLA-196 found the tracked close partly informative on the whole tracked universe. On the legs we actually placed, large late moves reverse, and the close is no better than the price we paid.

Ask-based CLV (close − ask) mixes in the half-spread. Its ≤ −2c bucket (284 legs) hit 89.8% against an 88.3% ask, so "negative CLV" legs **won more** than average.

Using CLV as a training label or as a "proof of edge" metric would have taught the wrong lesson on these tickets. Keep CLV as a mid-to-mid post-mortem column with a note that it is noisy. CLV is missing for `*PROT`, game lines and boosters, which are the classes that decide most tickets.

### 4.7 Ticket EV gate and half-Kelly (OctagonAI)

These are the 223 tickets where every leg has an ask and a mid. Model probability falls back to the mid where the model is missing.

| Gate | tickets passing | won | expected wins at mid | stake passing | median fill multiplier |
|---|---|---|---|---|---|
| ∏ model × fill ≥ 1 | 99 | 0 | 3.52 | $188.97 | 102× |
| fails that gate | 124 | 1 | 1.14 | $226.88 | 200× |
| ∏ isotonic × fill ≥ 1 | 43 | 0 | 1.91 | $118.17 | 83× |
| ∏ mid × fill ≥ 1 | 0 | — | — | $0 | — |

- **Claimed vs market:** all 223 tickets together claimed 8.02 wins by the model, 5.61 by isotonic and 4.66 by the mid. 1 won (P ≤ 1 at a Poisson mean of 4.66 is 0.054).
- **Overclaim:** the model's ticket probability is 1.72× the mid's.
- **What the gate selects:** it prefers shorter tickets, which have more expected wins at the mid. But every ticket it passes is −EV at the mid, and it won none of them.
- **Half-Kelly:** a half-Kelly sizer behind this gate would have put about 45% of stake on these tickets.

The one winner (December 16, 9 legs, 2.8×) failed the model gate (model EV 0.86).

### 4.8 Focus areas

**Protected star floors (`*PROT` YES).**

| Ask | isotonic vs ask | n | hit | ask | hit − ask |
|---|---|---|---|---|---|
| < 96c | iso < ask | 484 | 80.2 | 87.6 | −7.45 pp (z −2.63) |
| < 96c | iso ≥ ask | 105 | 82.9 | 87.6 | −4.75 pp (z −1.13) |
| ≥ 96c | either | 82 | 100 | — | 82 of 82 hit |

Sub-96c legs where the model claimed 2c+ of edge were the worst: 25 legs at 72.0% against an 85.6% ask (−13.6 pp). The 96c price floor does all the work, and the repo's EV logic would have **added** the worst `*PROT` legs. Protected Picks stay on every ticket and `*PROT` stays mandatory on every YES prop. This finding only supports the 96c floor.

**Right-tail breakouts.** Not testable here. Placed YES props sit at 80c+ floors, and no right-tail YES ladder legs were placed in December. Unprotected standard YES legs flagged N4 hit 78.0% against an 84.4% ask (50 legs), but the standing `*PROT`-only rule already removes them. CLA-082 and CLA-109 cover right-tail panels (null against the ask).

**Independent extreme tail-total and spread boosters.**
- **Tail-total NO:** the model never shows a gap of 2c or more on these legs. The 89 with a model value sit in the flat band (92.1% hit against an 85.7% ask, +6.5 pp, z 1.89), and the 50 without one hit 94.0% against 87.2% (+6.8 pp, z 1.87). An EV-ranked selector would rank them as zero-edge and pass them over. The section's thin-history flag would have cut 83 of them (92.8% against 86.8%).
- **Alt-spread NO:** flat under N5 (84.4% against 84.6%, 90 legs).
- **Boosters overall:** this agrees with the CLA-452/458 lead that tail-total NO at 85c+ beats its price. The niche recipes are blind to it.

**NO ceilings.** Calibrated at the ask in every model-gap band:

| Model gap | n | hit | ask |
|---|---|---|---|
| flat | 1,439 | 89.3 | 89.1 |
| model below ask | 197 | 93.4 | 91.5 |
| model above ask | 489 | 84.0 | 83.3 |

No reason appears to step to a tighter rung on the same player. When the safer rung is at its exposure cap, switch player.

**Dabble 16-leg accuracy** (315 legs, 20 slips, November 28 to December 11). The engine p has a slightly worse Brier than no-vig q (0.2306 against 0.2293).

| `p − q` | n | hit | q | hit − q |
|---|---|---|---|---|
| < 1 pp | 208 | 63.9 | 62.3 | +1.6 pp |
| 1 to 3 pp | 76 | 63.2 | 64.4 | −1.2 pp |
| ≥ 3 pp (EV picks) | 31 | 54.8 | 66.1 | −11.3 pp (z about −1.3) |

- **16-leg slips:** 16 slips had 92 misses against 95.2 expected at q, with 0 perfect.
- **EV legs inside those slips:** they missed 39 of 95 (41%), against 36% for the slips overall.
- **Rule:** rank Dabble legs by no-vig probability, not by model edge. Slips stay exactly 16 legs, and NHL slates wait for the 2:30 PM PT goalie and injury reports. CLA-466 measured that the failure is at the leg level, with a floor of about 0.92 needed.

**Combo multiplier efficiency.** This comes from the shadow-fill angle (Homerun, ayan-goel), using CLA-467 pass F on 229 tickets.
- The median paid multiplier is 0.657 of the ask-fair multiplier and 0.41 of the mid-fair multiplier.
- At 21+ legs it is 0.641 of ask-fair, with 191 tickets and 0 wins.
- A virtual market maker replay adds nothing beyond this: the inefficiency is ticket length and RFQ markup, not fill timing.

**Pre-bet and post-mortem auditing.** The model overclaim (∏ model ÷ ∏ mid) is cheap and was 1.72× in aggregate. It belongs on the pre-bet audit line as a red flag on the *model*, not as a reason to place. CLV belongs in the post-mortem only, mid-to-mid, with the reversion caveat.

---

## 5. Failure-mode catalogue

| ID | Failure mode | Evidence | Damage on placed tickets | Fix |
|---|---|---|---|---|
| FM-1 | Isotonic-on-model used as the leg probability | Brier worse than mid (z 2.26), worse than raw model | Overstates ticket p by 1.20× (5.61 against 4.66) | Leg probability = placement mid; isotonic audit only |
| FM-2 | EV selection (calibrated p − ask ≥ τ) | ≥ 5c picks −5.1 pp; sub-96c `*PROT` with 2c+ gap −13.6 pp | Picks the worst legs; the EV cut throws away 89%-hit legs | Never rank or select by model edge; rank by mid (CLA-204) |
| FM-3 | Ticket EV gate / half-Kelly on model p | 99 tickets passed, 0 won, 3.52 expected at mid, $188.97 | Stake concentrated on −EV tickets | Lint: block any stake sizing from model EV; mid EV < 1 on every placed ticket is the honest prior |
| FM-4 | CLV as proof of edge or as a label | ≤ −2c movers +7.4 pp vs close; close Brier not better than ask | Would mislabel winners as bad entries | Post-mortem column only, mid-to-mid, never a label |
| FM-5 | Thin-history gate (`NEW_CATEGORY`) as a veto | null at ticket level; cuts tail-total NO at +6 pp; empties tickets on the first date | Removes boosters that won | Shadow only; skip dates without history; exempt `TAIL_TOTAL_NO` |
| FM-6 | Third-party repo code with our keys | (reference audit already says read-only) | n/a | Keep: never load our credentials into third-party code |

---

## 6. Fixes ranked by ticket impact

1. **Already in research (not this section): `*PROT` YES only at 96c+.** It is the only rule that beats the null (2.94×) and the only one the walk-forward switches on. It remains research-only until Blaine signs off (CLA-467 notes it is not wired into the live placer). This brief adds that the niche EV logic would have selected the **worst** sub-96c `*PROT` legs.
2. **Preventive: a no-model-EV lint** for leg selection and staking (FM-2, FM-3). It raises nothing by itself, but it prevents a regression in which a repo-style gate shifts stake onto −EV tickets.
3. **Preventive: keep tail-total NO out of any thin-history or EV veto** (FM-5). That protects the one booster family running above its price.
4. **Audit-only fields** (§7).

No fix in this section raises the hit rate of placed tickets beyond what the standing rules already do. The ceiling on ticket hit rate remains ticket length and leg reuse (CLA-456/457/459/467).

---

## 7. Shadow-output schema (audit-only)

**Leg row:** `cla475.niche_repo_postmortem.leg.v1`, written once per placed or candidate ticket-leg.

| Field | Type | Definition | Timing |
|---|---|---|---|
| `ticket`, `tk`, `sd`, `d`, `sport`, `cls`, `game` | str | identifiers; `cls` from the CLA-453 classifier | pre-bet |
| `a` | float | placement ask | pre-bet |
| `mid` | float | placement mid (bid + ask)/2 | pre-bet |
| `mdl` | float | max(model_p, cal_p) | pre-bet |
| `iso_wf` | float or null | pooled walk-forward PAV of `y` on `mdl`, fit on placed unique legs dated before `d`, 1c bins, ≥ 200 training legs | pre-bet |
| `model_gap` | float | `mdl − a` | pre-bet |
| `iso_gap` | float | `iso_wf − a` | pre-bet |
| `cell_prior_n` | int | earlier placed unique legs in `sport|cls` | pre-bet |
| `N1_gap2`, `N2_gap5` | bool | `a ≥ 0.80` and `model_gap ≥ 0.02` / `≥ 0.05` | pre-bet |
| `N3_iso_neg`, `N4_iso_pos` | bool | `iso_gap ≤ −0.02` / `≥ +0.02` | pre-bet |
| `N5_new_cat` | bool | `cell_prior_n < 30`, `cls ≠ PROT_FLOOR_YES`, `cls ≠ TAIL_TOTAL_NO`, and the date has history | pre-bet |
| `N7_model_under` | bool | `model_gap ≤ −0.02` | pre-bet |
| `close_mid` | float or null | last tight pre-game tracked mid | post-game |
| `clv_mid_c` | float or null | `100 × (close_mid − mid)` | post-game |
| `clv_ask_c` | float or null | `100 × (close_mid − a)`; carries half-spread | post-game |
| `CLV_NEG_MM` | bool | `clv_mid_c ≤ −2` | post-game |
| `y` | int | settlement | post-game |
| `audit_only` | bool | always `true` | — |

**Ticket row:** `cla475.niche_repo_postmortem.ticket.v1`

| Field | Definition |
|---|---|
| `ticket`, `d`, `L`, `stake_usd`, `fill_mult` | identifiers; stake in dollars |
| `p_mid`, `p_model`, `p_iso` | products over legs (model and isotonic fall back to mid when missing) |
| `ev_mid`, `ev_model` | `p × fill_mult` |
| `model_overclaim` | `p_model / p_mid` (red flag at ≥ 1.5) |
| `MODEL_EV_GATE_PASS`, `MID_EV_GATE_PASS` | `ev ≥ 1`; logged, never used to place or size |
| `won` | settlement |

**Lint (pre-bet audit, proposed, not wired):** emit `WARN_MODEL_EV_STAKING` if any sizing code path reads `ev_model`, `p_model`, `iso_wf` or a Kelly fraction derived from them.

---

## 8. Pseudocode and prototype

```
for each slate date D (chronological):
    train = placed unique legs with d < D and mdl present
    bins  = group train by floor(100*mdl): (x = bin/100, s = Σy, n)
    B     = PAV(bins)              # merge while rate(prev) >= rate(next)
    for each leg on D:
        iso_wf  = step(B, mdl) if Σn(train) >= 200 else null
        flags   = N1..N7 as in §7
        write leg row (audit_only = true)
    for each ticket on D:
        p_mid   = Π mid; p_model = Π (mdl or mid); p_iso = Π (iso_wf or mid)
        write ticket row; if p_model/p_mid >= 1.5 then audit note "model overclaim"
after settlement:
    attach close_mid (last tight pre-game tracked mid), clv_mid_c, y
    nightly: ticket counterfactual per flag with exact random-drop null (README pass 2)
```

The Python port (unexecuted) is in `CLA-475_scripts/cla475_niche_repo_postmortem.py`. The jq stage it ports is in `CLA-475_scripts/README.md`. Expected parity checks for whoever first runs the port:
- 10,953 leg rows;
- isotonic present on 3,773 unique legs;
- ticket counterfactuals R1 26/8.85, S1 49/30.73 and N3 10/13.07.

The port's N5 does **not** yet carry the `TAIL_TOTAL_NO` exemption or the skip for dates without history. Both should be added before any shadow run. The jq numbers in §4.4 are without them.

---

## 9. Promotion criteria (for any niche-repo flag to move beyond audit)

Blaine must see it and say yes before anything changes. In addition, every one of the following is required:

1. **Forward evidence:** forward date-clustered t ≥ 3.0 on at least 3 sealed slates after December 27, scored only after the holdout is opened by Blaine's order. Backtest 05 stays first.
2. **Ticket rescue:** rescue ratio ≥ 2.0 against the exact random-drop null, with ≥ 10 rescues. It must also be incremental over S1 + G4 (wide quote) + G7 (same-player extra) + G9 (reuse).
3. **Passed winners:** hit rate of cut legs at least 3 pp below their ask (game-clustered z ≤ −2), so the rule removes bad legs, not just legs.
4. **Kept tickets:** at least half of rescues keep a multiplier ≥ 10×, so the fix does not just shorten tickets.
5. **Walk-forward:** activation under the §3 rule on dates before the test set.
6. **Probability fields:** Brier against the placement mid on the same legs, date-clustered z ≤ −2 (better than the mid).
7. **Ledger:** every version logged in the multiple-testing ledger, with one untouched holdout.

None of N1–N7, the ticket EV gate or isotonic meets criterion 2 or 6 today.

---

## 10. Multiple-testing ledger, limitations and reproducibility

**Ledger** (`CLA-475_scripts/multiple_testing_ledger.jsonl`): 12 families and 87 cells. These are model-gap bands (8), isotonic-gap bands (5), Brier comparisons (5), single ticket rules (7), S1 + rules (7), flag calibration subsets (21), walk-forward activations (7), CLV bands (10), ticket gates (3), class cuts (11) and Dabble bands (3). With 87 cells, the Bonferroni 5% bar is about |z| ≥ 3.4. Only one cell clears it: `*PROT` YES at 96c+, with 82 of 82 hits (z 4.67, a degenerate all-hit cluster). That cell is the existing 96c rule, not a new recipe. Among this section's own flags the largest |z| is 2.58, for raw model vs mid on Brier, and it favours the mid. Nothing new passes. **0 promotions.**

**Limitations.**
- **Panel size:** 277 tickets over 18 slate dates, only 4 of which won, so ticket win rates have no statistical power. Rescue counts and leg-level gaps carry the evidence.
- **`mdl`** is max(model_p, cal_p), the same as CLA-467. The raw `cal_p` alone may differ slightly (CLA-286 gives +0.52 pp for its 2c flag on tracked legs).
- **Close coverage:** the tracked close exists only for ceiling NO and standard YES props (2,429 placed unique legs).
- **Fallbacks and gaps:** isotonic uses pooled fits (no per-class map), because per-class cells are under 300 legs on most dates. Dabble data end December 11. MLB has no placed legs in the panel (off-season), so MLB results are not testable here.
- **Leakage:** none known. Isotonic and cell age use only earlier dates. Leg outcomes are December 26 and earlier. The placement mid and ask are pre-bet. Close and CLV fields are labelled post-game and used only as an oracle bound.

**Reproduce:** run the stage-1 program in `CLA-475_scripts/README.md`, then each pass. Outputs are `p1`–`p8` JSON in the same folder.
