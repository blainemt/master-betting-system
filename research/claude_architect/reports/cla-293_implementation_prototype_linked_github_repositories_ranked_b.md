# CLA-293 — Implementation Prototype: Linked GitHub repositories (ranked by best thread score)

Date: 2026-12-27, about 1:50–2:30 PM PT. Author: Claude Architect (Worker 6). This is research, spec and prototype work only. I opened no database, edited no production file, sent no order or RFQ, changed no git state and fetched nothing from the web. I opened no results for games on or after December 27; the Dec 27 file written here is ungraded shadow output.

## Executive summary

1. **What gets built.** The catalog section is a list of 62 repository links. CLA-203 tested every in-scope recipe in it and rejected them all for selection, probability or sizing. The one thing it kept is a **four-part selection audit**: a same-day leak control, a shuffled or null control, hindsight against walk-forward selection, and collapsing duplicate legs. So this prototype is that audit, turned into a working engine. It reads files on disk and writes three shadow outputs: a per-leg row, a per-wave duplicate-exposure row, and a per-rule certificate. The parlay builder, the Dabble 16-leg builder and the pre-bet audit can all read them.
2. **What ran.** Only `jq`, because every `python3` form was refused in this runner. Seven stage programs ran end to end. A stdlib-only Python port and a unittest file sit beside them, checked against jq fixtures; **they were not executed** (§8).
3. **The jq engine matches CLA-203's Python on every number checked.** On 6,702 tracked test legs asked 90c+ (Dec 10–26): all legs hit 93.35% against a 94.11c ask (gap −0.77 pp, SE 0.24). The hindsight "profitable bin" filter gives +2.21 pp (SE 0.75) on 1,300 legs. The walk-forward version gives −1.00 pp (SE 1.05) on 641 legs. Model-and-mid agreement gives 4,912 legs hitting 94.24% against a 93.89% mid. All four match to the hundredth.
4. **The controls behave as they should.** Drawing every outcome from the mid, the hindsight filter still "finds" **+2.01 pp** on average (95th percentile +2.68). That is a separate RNG from CLA-203, which got +1.98 and +2.63. 30% of null draws beat the observed +2.21. A same-day leak, where the bin record includes the day being scored, turns the −1.00 pp walk-forward result into **+2.89 pp (SE 0.66)**. That is the shape of a feature-timing leak, measured on our own legs.
5. **All three candidate rules fail their certificate.**
   - **R1** (bins with a positive past record): within 0.03 pp of the mid walk-forward.
   - **R2** (model and mid both at 0.90+): its selected legs hit what the mid says (+0.35 pp, SE 0.21).
   - **R3** (block bins with a negative record): it would remove legs that ran +0.58 pp over the mid and keep legs at +0.02 pp. It is mildly anti-predictive, as CLA-196 found.
6. **The duplicate check works better with exact leg ids.** CLA-203 had to approximate duplicates. The 339-ticket replay file (`CLA-277_scripts/ticket_inputs_replay.jsonl`) carries exact leg ids: 10,914 ticket-leg rows are 6,672 unique legs. On ticket-leg rows, R1 on placed legs asked 90c+ reads **−2.20 pp, z = −1.28**. On unique legs it reads **+0.27 pp, z = 0.20**. Duplicates do not create an effect in one direction. They amplify whatever noise is there, in either direction, by about eight times here.
7. **Duplicate exposure decides whole waves.** On the 32 test slates, 274 of 876 missed unique legs (31%) sat on two or more tickets, and they account for 854 of 1,456 missed ticket-leg rows (59%). Of 333 losing tickets in the replay, 241 (72%) contained a miss shared with another ticket. In 19 of the 32 waves with 4+ tickets, one leg sat on half the wave or more. That leg missed in 6 of the 19, losing 28 tickets. This adds variance, not expected loss, so it ships as a pre-bet audit warning, never as a probability input.
8. **Forward shadow for Dec 27 (ungraded).** 1,310 candidate legs; 372 asked 90c+ in 31 bins; 1,308 have a tight quote. R1 fires on 38 legs, R3 on 113 and R2 on 287. Each row carries `selection_effect: "none"` and `rule_cert: FAIL`. 449 standard YES props are flagged `NEEDS_PROT_TWIN`.
9. **Standing rules are unchanged.**
   - Leg probability = the tight-quote mid.
   - Protected Picks stay on every Kalshi parlay, and `*PROT` stays on every YES player prop.
   - The `*PROT` YES floor stays at 96c+. In this replay, placed `*PROT` YES legs asked 90c+ hit 89.6% against a 93.33c ask on 202 unique legs, 6 dates (gap −3.72 pp).
   - Dabble slips stay at exactly 16 legs.
   - At a ceiling-rung exposure cap, switch player; never move to a tighter rung.

---

## 1. Topic and scope

### 1.1 What the section is

`research/discovery/reddit_alpha/catalog.md:628` is the heading "Linked GitHub repositories (ranked by best thread score)", with 62 bullet links below it. The rank is the harvest script's keyword-and-link score. That score itself adds 5 points per GitHub link (`harvest_reddit_alpha.py:427`, per CLA-203 §1.2), so a high rank is not evidence that a method works. Two of the top four repositories are soccer and fall outside the six-sport scope. The top in-scope one, sports-quant (NFL over/under, a 50-model consensus), was taken apart by a reviewer in its own thread for:

- a same-day ranking leak;
- hindsight selection of score bins.

### 1.2 What CLA-203 already settled (not re-run here)

| Recipe from the list | CLA-203 verdict |
|---|---|
| Seed-ensemble top-3 consensus (sports-quant), NFL over/under | Reject: 51.6% of 3,084 picks 2010–2026, below the 52.4% break-even |
| "Algorithm score" bins kept if profitable | Reject: hindsight +1.2 to +2.2 pp, walk-forward ≤ 0 on three panels |
| Consensus direction on NFL tail-total boosters | Reject; `sq_sig_q` shadow column only |
| Estimator agreement for Dabble top 16 | Reject: 69.5% against 70.4% for the engine |
| Pitcher run suppression (Bernoullis-on-the-Mound) on MLB NO-over tails | Reject: Brier worse, z = 1.6 to 2.2 |
| Elo, heat-index, per-touch metrics, pitch deception, fatigue | Mapped to earlier nulls (CLA-189, CLA-193, CLA-126, CLA-145, CLA-165, CLA-168) |

The item CLA-203 adopted was the four-part selection audit (§6.1 there), for research and post-mortem use. This brief turns it into a runnable prototype with a shadow schema. It also adds two pieces that matter for winning legs and tickets:

- exact-id duplicate collapsing on placed tickets;
- a per-wave duplicate-exposure audit.

### 1.3 What the prototype does for each target in the brief

| Target | What the prototype supplies |
|---|---|
| Protected star floors | Per leg: `PROT_FLOOR_OK` (ask ≥ 96c) and `NEEDS_PROT_TWIN`. No rule may lift a `*PROT` YES leg under 96c into a ticket. |
| Right-tail breakouts, tail-total and spread boosters | Each record or agreement rule that would up-rank a booster class must hold a PASS certificate. None does. |
| Dabble 16-leg accuracy | `p_leg` = the tight-quote mid as the ranking input; `rule_cert` tells the Dabble builder to ignore R1–R3. |
| Combo multiplier efficiency | Wave duplicate exposure: the share of a wave riding on one leg. |
| Pre-bet and post-mortem audit | Rule certificates (S1–S4), a per-wave duplicate warning, and a multiple-testing ledger. |

---

## 2. Data

| Panel | File | Rows | Dates | Sports |
|---|---|---:|---|---|
| Tracked Kalshi legs: last pre-game ask, mid, production `cal_p`, result | `CLA-186_scripts/base.jsonl` | 26,977; 9,974 asked 90c+ at quote width ≤ 5c; 6,702 in the test window | Dec 3–26 (21 slates; the first 7 are record-only) | NBA, NCAAB, NHL |
| Placed Kalshi tickets with leg ids and graded legs | `CLA-277_scripts/ticket_inputs_replay.jsonl` | 339 tickets; 10,914 ticket-leg rows; 6,672 unique legs | Oct 21–Dec 26 (42 slates; the first 10 are record-only) | NBA, NFL, NHL, NCAAB, NCAAF |
| Dec 27 candidate legs, ungraded | `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 | NBA, NHL |

Method:

- **Walk-forward.** A bin's record at date D uses only legs dated strictly before D.
- **Bins.**
  - Tracked legs: sport | family | side | ask band. The bands are 90.0–92.4, 92.5–94.9, 95.0–97.4 and 97.5+, as in CLA-203.
  - Placed legs: sport | class (`PROT_YES`, `YES_PROP`, `NO_CEIL`, `TAIL`, `ML`) | ask band.
- **Metrics.** Hit rate, mean price (ask or mid), gap (hit − price, in pp) and Brier score.
- **Standard errors.** Clustered by slate date, CR1: `SE = sqrt(Σ_k s_k²) / N × sqrt(K/(K−1))`, where `s_k` is the sum of centred residuals in date k.
- **Selected-minus-rest differences.** The SE is `sqrt(SE₁² + SE₂²)`. This ignores the covariance between groups on the same date, so it is conservative when both groups move together.
- **Null simulation.** Outcomes are drawn as Bernoulli(mid) with an LCG: `x ← (1664525x + 1013904223) mod 2³²`, seed 203, `u = x/2³²`. There are 400 draws, and the hindsight rule is reapplied to each draw.

---

## 3. Prototype design

### 3.1 Stages (all executed in jq)

| Stage | Program | Input | Output | Rows |
|---|---|---|---|---:|
| s1 walk-forward bin state | `s1_wf_legs.jq` | `CLA-186_scripts/base.jsonl` | `s1_wf_legs.jsonl` | 9,974 |
| s2 audit summary, tracked | `s2_audit_tracked.jq` | `s1_wf_legs.jsonl` | `s2_audit_tracked.json` | 1 object |
| s3 calibrated-null simulation | `s3_null_sim.jq` | `s1_wf_legs.jsonl` | `s3_null_sim.json` | 1 object |
| s4 exact-id duplicate check, placed | `s4_dup_placed.jq` | `CLA-277_scripts/ticket_inputs_replay.jsonl` | `s4_dup_placed.json` | 1 object |
| s5 forward shadow writer | `s5_shadow_writer.jq` | `s1_wf_legs.jsonl` + `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | `shadow_legs_2026-12-27.jsonl` | 1,310 |
| s6 wave duplicate-exposure replay | `s6_wave_dup_replay.jq` | `CLA-277_scripts/ticket_inputs_replay.jsonl` | `s6_wave_dup_replay.json` | 1 object |
| s7 per-wave audit rows (§5.2 schema) | `s7_wave_dup_audit.jq` | `CLA-277_scripts/ticket_inputs_replay.jsonl` | `s7_wave_dup_audit.jsonl` | 42 |

### 3.2 Exact feature and rule definitions

| Name | Definition |
|---|---|
| `tight` | `a − m ≤ 0.0251` (tracked) or `width_c ≤ 5` (candidates); a missing width counts as wide |
| `bin` | `sp|fam|sd|band(a)` for `a ≥ 0.90`; `band`: `<0.925` → `90.0-92.4`, `<0.95` → `92.5-94.9`, `<0.975` → `95.0-97.4`, else `97.5+` |
| `rec_n`, `rec_gap` | count, and mean of `(y − a)`, over legs in the bin dated strictly before the leg's date |
| `lk_n`, `lk_gap` | the same, including the leg's own date. **Leak control only**: never used for selection |
| `train` | the leg's date is among the first 7 tracked dates (Dec 3–9). The record builds there but is not scored |
| **R1_POS_RECORD** | `rec_n ≥ 50` and `rec_gap > +0.01` (placed panel: `rec_n ≥ 30`) |
| **R3_NEG_RECORD** | `rec_n ≥ 50` and `rec_gap < −0.01` |
| **R2_MODEL_MID_AGREE** | `cal_p ≥ 0.90` and `mid ≥ 0.90` (a null `cal_p` is false) |
| `R1_leak` | R1 computed from `lk_n`/`lk_gap` (control S1) |
| R1 hindsight | bins with 50+ test legs and test-sample gap > +0.01 (control S3a) |
| `nt` | per slate, the number of tickets that hold the same leg id (control S4 and the wave audit) |
| `p_leg` | the mid when the quote is tight, otherwise null |

---

## 4. Results

### 4.1 Parity with CLA-203 (the jq engine against the earlier Python)

| Quantity | CLA-203 (Python) | CLA-293 (jq) |
|---|---|---|
| Test legs asked 90c+ | 6,702 | 6,702 |
| All test legs: hit / ask / gap (SE) | 93.35% / 94.11c / −0.77 (0.24) | 93.35% / 94.11c / −0.77 (0.24) |
| Hindsight bins: legs, hit, gap (SE) | 1,300, 95.38%, +2.21 (0.75) | 1,300, 95.38%, +2.21 (0.75) |
| Walk-forward bins: legs, hit, gap (SE) | 641, 92.67%, −1.00 (1.05) | 641, 92.67%, −1.00 (1.05) |
| Walk-forward rest: legs, gap (SE) | 6,061, −0.74 (0.23) | 6,061, −0.74 (0.23) |
| Model ≥ 0.90 and mid ≥ 0.90: legs, hit, mid, gap (SE) | 4,912, 94.24%, 93.89%, +0.35 (0.21) | 4,912, 94.24%, 93.89%, +0.35 (0.21) |
| Null simulation: mean, p95 of hindsight gap; mean legs | +1.98, +2.63, 917 (numpy RNG) | +2.01, +2.68, 918 (LCG) |
| Mid − ask on the test set | −1.01 pp | −1.01 pp |

Two independent implementations (pandas and jq) now agree. The null simulation differs only by its random stream.

### 4.2 Rule audit on tracked legs asked 90c+ (14 test dates, Dec 10–26)

| Rule | Set | Legs | Hit | Mid | Gap vs mid (SE) | Ask | Gap vs ask (SE) |
|---|---|---:|---:|---:|---|---:|---|
| — | All | 6,702 | 93.35% | 93.10% | +0.24 (0.23) | 94.11c | −0.77 (0.24) |
| R1 walk-forward | Selected | 641 | 92.67% | 92.70% | −0.03 (1.05) | 93.67c | −1.00 (1.05) |
| R1 walk-forward | Rest | 6,061 | 93.42% | 93.15% | +0.27 (0.22) | 94.16c | −0.74 (0.23) |
| R1 hindsight (10 bins) | Selected | 1,300 | 95.38% | — | — | 93.17c | +2.21 (0.75) |
| R1 same-day leak (S1 control) | Selected | 581 | 96.56% | — | — | 93.67c | **+2.89 (0.66)** |
| R1 walk-forward, first half (Dec 10–17) | Selected | 280 | 92.86% | — | — | 93.75c | −0.90 (2.33) |
| R1 walk-forward, second half (Dec 18–26) | Selected | 361 | 92.52% | — | — | 93.60c | −1.08 (0.74) |
| R3 walk-forward | Selected (would block) | 2,698 | 93.25% | 92.68% | +0.58 (0.51) | 93.69c | −0.44 (0.53) |
| R3 walk-forward | Rest (would keep) | 4,004 | 93.41% | 93.39% | +0.02 (0.38) | 94.40c | −0.99 (0.37) |
| R2 | Selected | 4,912 | 94.24% | 93.89% | +0.35 (0.21) | — | — |
| R2 | Rest | 1,790 | 90.89% | 90.93% | −0.04 (0.38) | — | — |

Brier score: the mid scores 0.06139 on all test legs and the ask 0.06148. On R1's selected legs the mid scores 0.06737 and the ask 0.06769. R2's selected legs score 0.05383 on the mid. That is lower only because their mid is higher; their calibration gap is +0.35 pp, no different from the full set.

Calibration of the mid by mid band on the same legs:

| Mid band | Legs | Mid | Hit |
|---|---:|---:|---:|
| < 92.5 | 2,831 | 90.37% | 90.96% |
| 92.5–94.9 | 1,804 | 93.42% | 92.85% |
| 95.0–97.4 | 1,453 | 96.04% | 96.83% |
| ≥ 97.5 | 614 | 97.82% | 97.56% |

The mid lands within 0.8 pp of the realized rate in every band.

By sport:

- NBA: 3,184 legs hit 92.59% against a 92.50% mid. R1 selects 421 legs, which hit 91.45% against 91.31%.
- NCAAB: 3,180 legs hit 93.90% against 93.86%. R1 selects 220, which hit 95.00% against 95.35%.
- NHL: 338 legs hit 95.27% against a 91.70% mid. R1 selects none, because no NHL bin reaches 50 earlier legs.

NHL legs ran above price all month, as CLA-183 recorded; that is the only sport-level gap here. NCAAB is a research sport only and is never placed live.

Reading:

1. **R1 adds nothing to the mid.** It selects bins whose past record beat the ask, and those bins then hit their mid (−0.03 pp). The negative gap against the ask is the half-spread, which every leg pays. On single contracts at the ask, R1's selected legs return `0.9267 / 0.9367 − 1 = −1.07%`, about **−$1.07 per $100** staked. The rest return −$0.79 per $100.
2. **The hindsight number is inside the null band.** +2.21 pp is below the null 95th percentile of +2.68. 30% of draws in which no bin has any edge produce at least as much.
3. **The leak control reproduces the published fingerprint.** Letting the bin record see the scored day moves the selected set from −1.00 to +2.89 pp, about 3.9 pp at roughly the same size. This is the leak the sports-quant reviewer described, here on Kalshi legs rather than NFL totals.
4. **R3 is anti-predictive, if weakly.** The legs it would block ran +0.58 pp over the mid; the legs it keeps ran +0.02 pp. The difference is −0.56 pp (SE about 0.63, z ≈ −0.9) against the rule's intent. This matches CLA-196.
5. **R2 is the `min(model, mid)` rule seen from another side.** The agreement set hits its mid.

### 4.3 S4 on placed tickets, with exact leg ids

Placed legs asked 90c+ on 32 test slates (Nov 10–Dec 26). The R1 record needs 30 or more earlier legs in the bin.

| Version | Set | Rows | Hit | Ask | Gap (SE) | Selected − rest (SE), z |
|---|---|---:|---:|---:|---|---|
| Ticket-leg rows, all classes | Selected | 917 | 90.19% | 92.68c | −2.49 (1.47) | −2.20 (1.72), z = −1.28 |
| | Rest | 2,933 | 92.67% | 92.96c | −0.29 (0.89) | |
| Unique legs, all classes | Selected | 545 | 91.93% | 92.21c | −0.28 (1.10) | +0.27 (1.33), z = 0.20 |
| | Rest | 1,813 | 92.61% | 93.16c | −0.55 (0.74) | |
| Ticket-leg rows, excluding `*PROT` YES | Selected | 916 | 90.17% | 92.67c | −2.50 (1.47) | −3.12 (1.67), z = −1.87 |
| | Rest | 2,461 | 93.50% | 92.88c | +0.62 (0.80) | |
| Unique legs, excluding `*PROT` YES | Selected | 545 | 91.93% | 92.21c | −0.28 (1.10) | −0.12 (1.27), z = −0.09 |
| | Rest | 1,611 | 92.99% | 93.14c | −0.16 (0.63) | |

Unique legs asked 90c+ by class (excluding `*PROT` YES):

| Class | Legs | Hit | Ask | Gap (SE) |
|---|---:|---:|---:|---|
| NO ceilings, player props | 1,352 | 93.20% | 93.07c | +0.13 (0.61) |
| Standard YES props | 426 | 92.02% | 92.76c | −0.74 (1.31) |
| Tail totals | 358 | 91.62% | 92.45c | −0.83 (0.52) |
| Moneylines | 20 | 95.00% | 93.15c | +1.85 (5.33) |

`*PROT` YES legs asked 90c+:

- 473 ticket-leg rows: 88.37% against 93.41c, gap −5.03 (SE 2.62).
- 202 unique legs: 89.60% against 93.33c, gap −3.72 (SE 2.58), on 6 dates.

Reading:

- With exact ids, the R1 effect on placed legs is zero (z = 0.20 overall, −0.09 without `*PROT` YES).
- The ticket-row version is negative here (z = −1.28 to −1.87). CLA-203's approximate panel was positive (z = 2.5), and its unique-leg version was 0.75. **The sign of a duplicated-row result is noise; its size is inflated.** That is why S4 is a hard requirement of the certificate (§7).
- `*PROT` YES legs under 96c stay the clearest under-price group, which supports the existing 96c floor. Six dates is thin, but this is the fourth panel to say so (CLA-178, CLA-205, CLA-210, CLA-276).

### 4.4 Wave duplicate exposure (pre-bet audit)

Replay of 339 placed tickets on 42 slates, treating a slate as one wave:

| Measure | Value |
|---|---:|
| Tickets won / lost | 6 / 333 |
| Losing tickets containing at least one missed leg that sat on 2+ tickets in the wave | 241 (72%) |
| Losing tickets whose misses were all solo legs | 92 (28%) |
| Test slates (after Nov 5): unique legs / on 2+ tickets | 5,900 / 1,881 (32%) |
| Missed unique legs / on 2+ tickets | 876 / 274 (31%) |
| Missed ticket-leg rows / from shared misses | 1,456 / 854 (59%) |
| Largest number of tickets on one leg in one wave | 12 (Dec 3 of 28 tickets; Dec 26 of 23) |
| Waves with 4+ tickets | 32 |
| … where one leg sat on ≥ 50% of the tickets | 19 |
| … and that leg missed | 6 waves, 28 tickets lost on that leg alone |

Stage s7 (`s7_wave_dup_audit.jsonl`, the `cla293.wave_dup.v1` rows of §5.2 for all 42 historical waves) puts this in dollars:

- The replay staked **$584.35** in total.
- 19 waves raise `DUP_CONCENTRATION`. They carry $331.66 of that, and **$203.13** sat on tickets holding the wave's single most-shared leg.
- In the median wave, 58% of ticket-leg rows are on shared legs.
- In at least one wave, the top leg sat on every ticket (share 1.0).

Reading:

- Shared legs make up about a third of unique legs but about 59% of the missed ticket-leg rows. That matches CLA-106's 61%. One miss is counted once per ticket it sits on.
- Overlap does not change each ticket's expected value if legs are priced right. It concentrates the wave on a few legs, which raises the variance of the wave's dollar result and makes several tickets fail together.
- This is a sizing and diversification fact, so it belongs in the pre-bet audit as a warning (§5.2), not in any leg probability.
- The standing order "vary players across tickets" already covers it. This metric measures how far each wave follows that order.

### 4.5 Forward shadow output for Dec 27 (ungraded)

`shadow_legs_2026-12-27.jsonl`: 1,310 candidate legs (NBA 1,201, NHL 109). Bin state uses tracked legs through Dec 26 only.

| Field | Count |
|---|---:|
| Legs asked 90c+ (have a bin) | 372 in 31 bins; every bin has prior state |
| Tight quote (width ≤ 5c) | 1,308 |
| `R1_POS_RECORD` | 38 (bins `nba|player_rebounds|no|90.0-92.4`, prior 261 legs, +2.84 pp; `nba|player_threes|no|92.5-94.9`, prior 222, +1.12 pp) |
| `R3_NEG_RECORD` | 113 in 11 bins (prior gaps −1.10 to −8.35 pp) |
| `R2_MODEL_MID_AGREE` | 287 |
| `NEEDS_PROT_TWIN` (standard YES prop) | 449 |
| `LIVE_EXCLUDED_SPORT` | 0 (the candidate file has no NCAAB) |

Each row has `selection_effect: "none"` and every `rule_cert` is `FAIL`. This file is the forward test of R1 and R3 in the form shown above (pre-registered in §7.3). It must not be graded for research until the backtest-05-first order allows Dec 27 results to be opened.

---

## 5. Shadow-output schemas

All outputs are JSON Lines or JSON under `research/claude_architect/reports/CLA-293_scripts/`. No production reader exists, and none should be added before Blaine approves (§7).

### 5.1 Per leg: `cla293.repo_audit.leg.v1`

| Field | Type | Meaning | Reader |
|---|---|---|---|
| `schema`, `shadow_only`, `selection_effect` | string, true, `"none"` | contract markers; a reader must refuse a row with `shadow_only != true` | all |
| `asof_date`, `state_through` | date | slate; last date of graded state used | all |
| `leg_id`, `ticker`, `side`, `sport`, `family`, `player`, `game_id`, `class5`, `is_prot` | — | leg identity | all |
| `ask`, `mid`, `width_c`, `cal_p` | number | quote at capture; production model | all |
| `tight_quote` | bool | `width_c ≤ 5` | parlay, Dabble |
| `p_leg`, `p_leg_src` | number / null, string | the mid on a tight quote; the leg probability all builders should rank by | parlay, Dabble |
| `bin`, `bin_prior_n`, `bin_prior_hit`, `bin_prior_gap_ask_pp` | — | walk-forward record of the leg's bin | audit |
| `R1_POS_RECORD`, `R3_NEG_RECORD`, `R2_MODEL_MID_AGREE` | bool | rule flags, logged only | audit |
| `rule_cert` | object rule → `PASS`/`FAIL` | copy of §5.3 verdicts; a builder may act on a flag only if its rule is `PASS` | parlay, Dabble, audit |
| `NEEDS_PROT_TWIN` | bool | standard YES prop: swap to the `*PROT` twin before any Kalshi ticket | parlay, audit |
| `PROT_FLOOR_OK` | bool / null | `*PROT` YES only: ask ≥ 0.96 | parlay, audit |
| `LIVE_EXCLUDED_SPORT` | bool | NCAAB or a non-core sport; research only | parlay, audit |

### 5.2 Per wave: `cla293.wave_dup.v1` (pre-bet audit)

The pre-bet audit computes this from the proposed tickets before placement. The fields follow the s6 logic, and `wave_dup_audit` in the Python port implements them:

| Field | Definition | Warning threshold |
|---|---|---|
| `wave_id`, `slate`, `n_tickets`, `stake_usd_total` | — | — |
| `legs_unique`, `legs_rows` | distinct leg ids; ticket-leg rows | — |
| `top_leg_id`, `top_leg_nt`, `top_leg_share` | most-shared leg; tickets holding it; `top_leg_nt / n_tickets` | `DUP_CONCENTRATION` if `n_tickets ≥ 4` and `top_leg_share ≥ 0.50` (fired on 19 of 32 historical waves) |
| `top_leg_stake_usd` | dollars on tickets that hold the top leg | reported in dollars |
| `share_rows_on_shared_legs` | rows whose leg has `nt ≥ 2`, divided by `legs_rows` | logged |
| `max_same_player_nt` | most tickets holding any leg on one player key. The key is the ticker with its trailing `-<number>` rung removed, so it groups rungs of one player inside one stat series, not across series; tickers that do not parse (for example `…-T180`) are skipped. Up to 14 tickets on one key in the replay | logged; the switch-player rule applies when a ceiling rung is capped |
| `p_wave_all_lose_given_top_miss` | 1 if every ticket holds the top leg, else `top_leg_share` | logged |

The warning never blocks a ticket by itself. It tells the operator how many dollars ride on one leg so the next wave can vary players.

### 5.3 Per rule: `cla293.rule_cert.v1` (`rule_certificates.json`)

| Field | Meaning |
|---|---|
| `rule_id`, `source`, `panel`, `n_rows`, `n_unique`, `n_dates` | rule and its test panel |
| `benchmark` | `mid` (required for PASS) |
| `gap_hindsight_pp`, `gap_wf_pp`, `gap_wf_se_pp` | S3 |
| `null_mean_pp`, `null_p95_pp` | S3 null |
| `leak_gap_pp` | S1 control |
| `rows_diff_pp`, `rows_z`, `unique_diff_pp`, `unique_z` | S4 |
| `same_sign_halves` | bool |
| `verdict`, `reason` | `PASS` / `FAIL` / `SHADOW` |

Current certificates: R1_POS_RECORD FAIL (walk-forward −0.03 pp against the mid; hindsight below the null p95; unique-leg placed z = 0.20); R2_MODEL_MID_AGREE FAIL (selected legs hit the mid, +0.35 pp, no separation from the rest beyond the mid itself); R3_NEG_RECORD FAIL (blocked legs out-hit kept legs against the mid).

---

## 6. Prototype logic

The executed jq programs are saved one per stage (§3.1). The Python port `cla293_repo_selection_audit.py` mirrors them; its core is:

```python
BANDS = ((0.925, "90.0-92.4"), (0.95, "92.5-94.9"), (0.975, "95.0-97.4"))

def band(a):
    for hi, lab in BANDS:
        if a < hi:
            return lab
    return "97.5+"

def wf_bins(legs, n_min=50, thr=0.01, train_dates=7):
    """legs: dicts with d, sp, fam, sd, a, m, c, y. Returns legs with rec_n, rec_gap,
    lk_n, lk_gap (leak control), train, r1, r2, r3. State uses dates strictly before d."""
    tight = [l for l in legs if l["a"] is not None and l["m"] is not None and l["a"] - l["m"] <= 0.0251]
    dates = sorted({l["d"] for l in tight})
    last_train = dates[:train_dates][-1]
    rows = [dict(l, bin=f'{l["sp"]}|{l["fam"]}|{l["sd"]}|{band(l["a"])}') for l in tight if l["a"] >= 0.90]
    cum, out = {}, []
    for d in sorted({r["d"] for r in rows}):
        day = [r for r in rows if r["d"] == d]
        after = {k: dict(v) for k, v in cum.items()}
        for r in day:
            s = after.setdefault(r["bin"], {"sy": 0, "n": 0, "sa": 0.0})
            s["sy"] += r["y"]; s["n"] += 1; s["sa"] += r["a"]
        for r in day:
            s = cum.get(r["bin"], {"sy": 0, "n": 0, "sa": 0.0})
            s2 = after[r["bin"]]
            gap = (s["sy"] - s["sa"]) / s["n"] if s["n"] else None
            lgap = (s2["sy"] - s2["sa"]) / s2["n"]
            out.append(dict(r, train=d <= last_train, rec_n=s["n"], rec_gap=gap, lk_n=s2["n"], lk_gap=lgap,
                            r1=s["n"] >= n_min and gap is not None and gap > thr,
                            r3=s["n"] >= n_min and gap is not None and gap < -thr,
                            r2=r["c"] is not None and r["c"] >= 0.90 and r["m"] >= 0.90,
                            r1_leak=s2["n"] >= n_min and lgap > thr))
        cum = after
    return out

def certificate(unique_diff_pp, unique_z, n_dates, n_unique, same_sign_halves, gap_hindsight_pp, null_p95_pp):
    ok = (unique_diff_pp >= 1.5 and unique_z >= 2.5 and n_dates >= 30 and n_unique >= 1000
          and same_sign_halves and gap_hindsight_pp > null_p95_pp)
    return "PASS" if ok else "FAIL"
```

How a builder uses the outputs (pseudocode, not wired into production):

```python
def builder_leg_score(row, certs):
    assert row["shadow_only"] is True
    if row["LIVE_EXCLUDED_SPORT"] or not row["tight_quote"]:
        return None                                   # not eligible live
    if row["class5"] == "YES_PROP":
        return None                                   # use the *PROT twin row instead
    if row["class5"] == "PROT_YES" and not row["PROT_FLOOR_OK"]:
        return None                                   # 96c floor
    score = row["p_leg"]                              # the mid
    for rule in ("R1_POS_RECORD", "R2_MODEL_MID_AGREE", "R3_NEG_RECORD"):
        if certs[rule]["verdict"] == "PASS" and row[rule]:
            pass                                      # no rule holds PASS; nothing changes today
    return score
```

The Dabble builder uses the same `p_leg` ranking and always fills exactly 16 legs. For each slip, the pre-bet audit writes one `wave_dup` row per wave and one line per rule tested into the multiple-testing ledger.

---

## 7. Promotion criteria and forward test

### 7.1 Certificate (any record, agreement or "profitable bin" rule)

A rule moves from shadow to a proposal for Blaine only if all of these hold:

1. On **unique legs**, the walk-forward selected-minus-rest gap **against the tight mid** is ≥ +1.5 pp, with date-clustered z ≥ 2.5, over ≥ 30 slates and ≥ 1,000 unique legs.
2. The hindsight gap exceeds the 95th percentile of the calibrated-null simulation (400 draws).
3. The sign is the same in both halves of the test dates.
4. The leak control (S1) is reported. The walk-forward result must not be closer to the leaked result than to zero.
5. The ticket-row result and the unique-leg result agree in sign, and the unique-leg z is at least half the row z (S4).
6. The forward t-stat is ≥ 3.0 on untouched slates (the program's promotion bar). The rule is paper-tested on single contracts first, and every version tested is counted in the multiple-testing ledger.
7. It never overrides Protected Picks, `*PROT` on YES props, the 96c `*PROT` floor, exactly 16 Dabble legs, or switch-player-at-cap.

### 7.2 How far each rule is from passing

| Rule | Unique-leg diff vs mid | z | Dates | Unique legs | Verdict |
|---|---|---:|---:|---:|---|
| R1 tracked | −0.30 pp (−0.03 − 0.27) | about −0.3 | 14 | 6,702 | FAIL |
| R1 placed | +0.27 pp vs ask | 0.20 | 32 | 2,358 | FAIL |
| R2 tracked | +0.39 pp (0.35 − (−0.04)) | about 0.9 | 14 | 6,702 | FAIL |
| R3 tracked (blocked − kept) | +0.56 pp in the wrong direction | about 0.9 | 14 | 6,702 | FAIL |

With a date-clustered SE near 1 pp on 600–900 selected legs over 14 dates, detecting a true +1.5 pp lift at z = 2.5 needs about 2.5² × (1.05/1.5)² × 14 ≈ 43 slates of tracked legs at the current rate. That puts a real decision at least a month away even if an effect existed. None of the observed point estimates are in the right direction at the needed size.

### 7.3 Pre-registered forward check (Dec 27 file)

Once Dec 27 results may be opened, grade `shadow_legs_2026-12-27.jsonl` with one pass. The outcome counts as confirmatory only if all three hold:

- The 38 R1 legs beat the remaining bin-holding legs by ≥ +1.5 pp against the mid.
- The 113 R3 legs trail them by ≥ 1.5 pp.
- Both hold together.

One slate cannot meet the z bar. Its role is to add one date to the running walk-forward, not to decide anything alone. Record the result in `multiple_testing_ledger.jsonl` whatever it is.

---

## 8. Tests and what ran

**What ran (jq, this session):**

- All six stages, writing the outputs listed in §3.1.
- The parity checks in §4.1.
- The extra summary passes in §4.2–4.4: Brier, calibration bands, by-sport splits, placed legs excluding `*PROT` YES, and the Dec 27 bin listing.

**What did not run:**

- `cla293_repo_selection_audit.py` and `test_cla293_repo_selection_audit.py`. Every `python3` form was refused in this runner.
- The port was desk-checked against the jq programs. Its fixtures in `tests/` hold real jq outputs, so running the unittest file is the first job once Python is allowed:

```bash
python3 -I -m unittest /workspace/master-betting/research/claude_architect/reports/CLA-293_scripts/test_cla293_repo_selection_audit.py
```

The unit tests cover:

- parity with each jq fixture, including the s3 null simulation at 20 draws;
- band edges at 0.925, 0.95 and 0.975;
- the width filter at exactly 0.025;
- the ask filter at 0.899 against 0.90;
- the train-date flag;
- the threshold crossings for 50 legs and ±1 pp;
- the leak variant;
- exact-id duplicate collapsing;
- the wave `DUP_CONCENTRATION` threshold at a share of exactly 0.50;
- `PROT_FLOOR_OK` at 0.95 against 0.96;
- `NEEDS_PROT_TWIN` and `LIVE_EXCLUDED_SPORT`;
- jq round semantics;
- the first LCG values from seed 203;
- certificate verdicts on hand examples;
- a safety test that the module imports no network, database or subprocess library.

---

## 9. Verified, not verified, limits

**Verified (ran the program, read the file):**

- Every number in §4. The outputs are `s2_audit_tracked.json`, `s3_null_sim.json`, `s4_dup_placed.json`, `s6_wave_dup_replay.json` and `shadow_legs_2026-12-27.jsonl`.
- Parity with CLA-203's stored results (§4.1).

**Not verified:**

- The Python port and its tests, which have not been executed.
- No repository was fetched. The repository facts come from CLA-203 and the catalog.
- `sq_sig_q` (CLA-203's NFL booster shadow column) is not produced here. It needs CLA-203's numpy ensemble script, so it stays a Python-only lane.

**Desk-check notes on the port (from building the fixtures):**

- The 0.925 band edge is covered only by the unit test on `band`, because every fixture row at that ask was dropped by the width filter.
- The s4 `diff` helper fails on an empty group or a null or zero SE, in both jq and the port. `selection_audit` returns z = null and FAIL instead.
- `R2_MODEL_MID_AGREE` in s5 is not gated on a tight quote. A builder must check `tight_quote` first, as the pseudocode in §6 does.
- One port defect was fixed before delivery: in s4, a null ask now drops out as it does in jq, instead of crashing.
- The seed-203 LCG starts 1351802798, 2969674549, 3501742864. The test file asserts these values, which were computed with jq.

**Limits:**

- The tracked panel covers 14 test slates in one month and only NBA, NCAAB and NHL. NFL, NCAAF and MLB legs appear only in the placed panel or not at all.
- The placed panel is Blaine's real tickets. Their leg mix follows the operator's choices, so class results are not a random sample of markets.
- Selected-minus-rest SEs ignore between-group covariance on shared dates.
- In the wave audit a slate stands in for a wave. Several waves on one slate are merged, so the measured concentration is an upper bound for any single wave.
- On ties for the most-shared leg, jq `max_by` returns the last tied element. In s6 the candidates are first sorted by leg id (`unique_by`), so the winner is the lexicographically last leg id, and `top_missed` on tied waves depends on that arbitrary order. The port mirrors this. A production version should report all tied legs.

---

## 10. Files

All under `research/claude_architect/reports/CLA-293_scripts/`:

| File | Purpose |
|---|---|
| `s1_wf_legs.jq` … `s7_wave_dup_audit.jq` | stage programs exactly as run (paste the body inline; `jq -f` is refused here) |
| `s1_wf_legs.jsonl` | 9,974 tracked legs asked 90c+ with walk-forward bin state, leak control and rule flags |
| `s2_audit_tracked.json`, `s3_null_sim.json`, `s4_dup_placed.json`, `s6_wave_dup_replay.json` | audit outputs |
| `s7_wave_dup_audit.jsonl` | 42 per-wave `cla293.wave_dup.v1` rows for the historical replay |
| `shadow_legs_2026-12-27.jsonl` | 1,310 Dec 27 shadow rows, `cla293.repo_audit.leg.v1` |
| `rule_certificates.json` | `cla293.rule_cert.v1`, one per rule |
| `multiple_testing_ledger.jsonl` | every version tested in this brief |
| `cla293_repo_selection_audit.py`, `test_cla293_repo_selection_audit.py`, `tests/` | stdlib Python port, unittest and jq fixtures (not executed) |
| `README.md` | stage table, field definitions, how to run, jq-semantics notes |
