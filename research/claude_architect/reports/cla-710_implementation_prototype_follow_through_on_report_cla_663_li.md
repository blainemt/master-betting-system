# CLA-710 — Implementation prototype: follow-through on CLA-663 (BUM × live and sharp-market integration), pass 2

Claude Architect Worker 5, 2026-12-28 (session started 07:57 AM PT). Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted no daemons, and made no commits or pushes. I opened no SQLite database and no `-wal`/`-shm` file. I printed no secrets.

**What actually ran.** Every number here comes from inline `jq` over JSON/JSONL/CSV files on disk. The prototype that ran is `CLA-710_scripts/stage_u2_ump_block.jq`. It passed **102 of 102** hand-derived golden checks and ran on a real 2026 slate. The Python port and its unittest (`cla710_ump_block.py`, `test_cla710_ump_block.py`) were written against the jq outputs but **never executed**, because `python3` needed approval in this runner.

All MLB data ends 2026-09-27, so the December 27+ holdout cannot be touched.

Personas:
- **Devon** built the stage and the four new tests.
- **Maya** red-teamed them (section 8).
- **Sora** asked the question no earlier BUM brief asked: *the umpire is shared by both starters, so does he couple their strikeout legs?* That is a combo-construction question, not a pricing one (section 3).

---

## 0. Verdict

1. **No change to any live rule.** BUM stays a weight-0 INFO tag. This pass merges it with the CSAE tag into one executable MLB umpire block (`cla710.mlb_ump_block.leg.v2` plus a ticket-level row) that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. Every row carries `action = parlay_action = dabble_action = "NONE"` and `bum_weight = 0`.
2. **The one use CLA-663 left open, BUM as a tie-break between equal legs, is null on real data.**
   - Setup: on 2026 Kalshi strikeout legs at 85–97c, among legs on the same date in the same 1c bucket, pick the one the umpire favours.
   - BUM: **+0.35 pp hit − mid (SE 0.98, 1,610 buckets)**.
   - CSAE: +1.03 pp (SE 0.89).
   - A **random** tie-break: −1.16 pp (SE 0.89).
   - Noise alone moves this ±1 pp, so the tie-break role is closed as well.
3. **New data, season-ahead realisation 2024–2026 (FBQ-822 walk-forward, 14,367 starts).**
   - In 2024 the BUM strikeout shift realised **6.7× its predicted size (t 3.9)**.
   - In 2025 it realised 0.27× (t 0.1); in 2026, 1.09× (t 0.5).
   - The seasons disagree (Cochran Q 7.4 on 2 df, p ≈ 0.025). Pooled over 2025–2026: 0.67× (SE 1.40).
   - The 2024 spike did not repeat in 2025, the last season without challenges. So the ABS challenge system cannot be the reason the effect is small in 2026. The effect is small because it was always about 0.016 K per SD, and 2024 was an outlier.
4. **Sora's question: opposing starters' strikeout legs are close to independent.**
   - On model residuals, same-game opposing-starter correlation is **r = 0.002 (SE 0.012, 7,182 games)**, the same as a same-date placebo.
   - On real Kalshi mid residuals, r = **0.043 (SE 0.022)**. Two 90c YES floors on the same game would hit together about **0.4 pp** more than their product implies.
   - BUM does not change this: the correlation by umpire third is −0.027 / 0.017 / 0.010, each with SE 0.020.
   - Pairs of 85c+ NO ceilings on the same game hit 78.75% against an 80.24% product. That gap is fully explained by the known −0.8 pp per-leg NO-ceiling class effect, not by coupling.
5. **Sharp-book check that CLA-663 said could not be done: SBR de-vigged game totals for 2024–2025 (4,037 games).**
   - The leftover after the market on the BUM run shift is **−0.28 probability per run (SE 0.47)**. The mechanism predicts about +0.09.
   - So BUM adds nothing to a sportsbook total, and the MLB tail-total booster branch gets no umpire input.
6. **Persistence correction for the record.** FBQ-822's season-to-season r for raw BUM is **0.715 → 0.675 → 0.619** (2023→24, 24→25, 25→26). CLA-663 section 1 called it 0.95, but that is CLA-199's decay weight λ, not a correlation. The stale-prior penalty is therefore larger than CLA-663 said, which is one more reason to keep weight 0.
7. **Promotion bar is unchanged from CLA-663 §9, plus one pre-registered realisation test (section 7).** Expect the BUM line to retire on 2027-11-15.

---

## 1. Data used (all leak-free with respect to each prediction)

| Source | Rows | New in this pass? | Use |
|---|---:|---|---|
| `freebuff_runs/fbq822_work/audit_inputs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv` | 4,781 / 4,789 / 4,797 K starts (2024/25/26); 2,391 / 2,395 / 2,399 game-run rows; 4,037 SBR totals (2024–25) | **yes** (CLA-289 used only the 2026 Kalshi side) | T1, T1b, T2, T4. Folds are season-ahead and expanding: F1 trains on 2023 (2,388 games) and scores 2024; F3 trains on 2023–25 (7,174 games) and scores 2026. Columns: `mu_base` (no umpire), `mu_bum` (isolated BUM model), `outcome` |
| `fbq822_work/analyze_results.json` | — | **yes** | Fold sizes, guardrails ("SBR consensus_p_over is de-vigged fair"), umpire year-over-year stability |
| `CLA-663_scripts/l663.jsonl` | 28,034 KXMLBKS YES rungs, 2,379 games, 184 dates | reused | T2k, T3, replay |
| `CLA-289_scripts/prior_ump_f3.jsonl` | 102 umpires (2023–25 pooled shrunk BUM) | reused | Prototype prior table |

Definitions:
- **BUM shift** x = mu_bum − mu_base, in strikeouts per start or runs per game.
- **Realisation slope** b comes from regressing e = y − mu_base on x with date-clustered sandwich SE. b = 1 means the shift is correctly sized; b = 0 means it is noise.
- Kalshi legs use the tight filter (width ≤ 5c at the last pre-game quote). The mid is (bid + ask)/2.

---

## 2. T1 / T1b: does the BUM shift realise, season by season?

### 2.1 Strikeouts per start (`out_t1_season_realization.json`, `out_t1b_tercile_contrast.json`)

| Season (fold) | n starts | mean \|shift\| K | SD of shift | Realisation b (SE, t) | MSE gain of mu_bum over mu_base (SE, t) | Friendly − unfriendly third, observed K | Predicted K | Contrast t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 (F1) | 4,781 | 0.0150 | 0.0194 | **6.70 (1.73, 3.87)** | +0.00456 (0.00129, 3.53) | **+0.327** | 0.041 | 3.86 |
| 2025 (F2) | 4,789 | 0.0138 | 0.0179 | 0.27 (1.97, 0.13) | +0.00015 (0.00127, 0.12) | +0.026 | 0.038 | 0.32 |
| 2026 (F3) | 4,797 | 0.0124 | 0.0162 | 1.09 (1.99, 0.55) | +0.00090 (0.00106, 0.85) | +0.060 | 0.034 | 0.70 |
| Pooled, inverse-variance | 14,367 | | | 3.06 (1.09, 2.81); **Q = 7.42, df 2, p ≈ 0.025** | | | | |
| 2025 + 2026 | 9,586 | | | 0.67 (1.40) | | | | |

Read:
- **2024 is an outlier, not a trend.**
  - The 2024 friendly-minus-unfriendly gap of +0.33 K is eight times the predicted 0.04 K. The next season it is 0.03 K against a predicted 0.04, which is exactly the model size.
  - With p ≈ 0.025 on heterogeneity, the three seasons do not share one effect.
  - The likeliest reading is a 2024-specific coincidence: umpire assignment in 2024 may have correlated with something mu_base misses (park, opponent, roof, umpire crews' schedules). It is not evidence of a real effect of BUM.
- **ABS challenges are not the explanation.** 2025 had no regular-season challenges and still shows no effect, so CLA-663's Maya point about challenges is unneeded for the 2026 null. It may still matter for 2027 and later.
- **Size in 2026.** One SD of BUM shift realises **0.018 K per start** (b 1.09 × SD 0.0162). On a mid-band strikeout rung that is about 0.3 pp at most, and under 0.1 pp at 90c+. This matches CLA-663 §2.1.
- **Brier (count analogue).** mu_bum beats mu_base by 0.0009 K² per start in 2026 (t 0.85), against an MSE of about 4–6 K². That is a 0.02% improvement.

### 2.2 Game total runs (the booster branch)

| Season | n games | Realisation b (SE) | MSE gain (SE) |
|---|---:|---:|---:|
| 2024 | 2,391 | −6.28 (5.12) | −0.0048 (0.0034) |
| 2025 | 2,395 | −5.76 (6.27) | −0.0029 (0.0031) |
| 2026 | 2,399 | +1.37 (6.61) | +0.0004 (0.0028) |

On total runs, BUM is harmful or null in every season. It must not feed `tail_total_boosters.py` or any MLB NO Over leg.

### 2.3 T4: against the sharp book, SBR de-vigged totals 2024–2025 (`out_t4_sbr_totals.json`)

- **Sample.** n = 4,037. The most common lines are 8.5 (974 games), 8 (707), 7.5 (686) and 9 (537). The over hit 47.0% against a 50.0% mean de-vigged price; pushes on whole-number lines count as misses.
- **Brier.** The market scores 0.24998. FBQ-822's full model scores 0.25514, so it **loses by 0.0052 (t −4.0)**. That loss belongs to the whole FBQ-822 model, not to BUM alone.
- **BUM's own part.** Regressing (over − p_market) on the BUM run shift gives −0.58 (SE 0.58) in 2024, +0.23 (0.77) in 2025 and **−0.28 (0.47) pooled**, in probability per run. One SD of shift is 0.017 runs, so the pooled effect is −0.5 ± 0.8 pp per SD.
- **Expected size.** The mechanism predicts about +0.15 pp per SD (0.017 runs × roughly 0.09 density at the line). The data cannot tell that apart from zero, and the sign is wrong.

---

## 3. T2 / T2k: Sora's same-game coupling test

**Why it matters.** Both starters face the same plate umpire, the same park and the same weather. If that common shock is material, then two strikeout legs from one game are not independent:
- Both-YES (or both-NO) stacks would be under-priced by the product.
- Mixed YES/NO stacks would be over-priced.

A good-day or bad-day umpire is the obvious channel, and BUM is the obvious prior on it.

### 3.1 On model residuals, 2024–2026 (`out_t2_same_game_counts.json`)

The residual is standardised as e = (K − mu_base)/√mu_base for each starter, then correlated across the two starters of a game.

| Season | Same-game r (n games) | Same-date, other-game placebo r |
|---|---:|---:|
| 2024 | +0.003 (2,390) | −0.015 |
| 2025 | +0.005 (2,394) | +0.003 |
| 2026 | −0.004 (2,398) | −0.025 |
| Pooled | **+0.0015 (SE 0.012, 7,182)** | |
| By game BUM-shift third: unfriendly / mid / friendly | −0.027 / +0.017 / +0.010 (SE 0.020 each) | |

### 3.2 On real Kalshi mids, 2026 (`out_t2k_same_game_kalshi.json`; 2,044 games with both starters quoted)

| Pair type (one leg per starter) | n games | Joint hit | Product of mids | Joint − product (date-clustered SE) |
|---|---:|---:|---:|---:|
| Mid-band residual correlation (rung nearest 50c, both within 25–75c) | 2,038 | — | — | **r = +0.043 (SE 0.022)** |
| YES floor + YES floor, both 85–97c | 989 | 81.50% | 80.04% | +1.45 pp (1.21) |
| NO ceiling + NO ceiling, NO price 85–97c | 1,779 | 78.75% | 80.24% | −1.49 pp (0.94) |
| YES floor + NO ceiling (mixed) | 1,259 | — | — | −1.12 pp (1.10) |

Read:
- **The common shock is at most small.** r 0.043 on the market's residual (t 1.9) against 0.002 on the model's.
  - The gap is plausible: Kalshi mids carry lineup and scratch information that both starters share and that mu_base does not.
  - At r 0.043, two 90c YES floors hit together 0.043 × 0.09 ≈ **+0.4 pp** above the product. The observed +1.45 ± 1.21 fits that and also fits zero.
- **NO-NO pairs are independent once the class effect is allowed for.** Each 85c+ NO ceiling runs about 0.79 pp under its mid (CLA-663 §3.3). Independence then predicts 80.24 − 0.79 × 1.79 ≈ **78.83%**. The observed figure is 78.75%.
- **BUM does not modulate coupling.** The thirds are −0.027 / +0.017 / +0.010, flat within SE.

**Rule consequence: none.**
- There is no correlation case for or against putting both starters of one game on a ticket.
- The CLA-449 "one leg per game" construction rule stays, because it is an exposure rule, not a pricing one.
- For Dabble, an MLB slate can carry both starters of a game without any coupling penalty. Slips stay exactly 16 legs.
- The prototype logs `same_game_pair_joint_lift_pp` (r 0.043) so the post-mortem can watch it.

---

## 4. T3: the tie-break use (`out_t3_tiebreak.json`)

CLA-663 §9 allowed one possible future BUM role: a **tie-break between otherwise equal legs**. T3 tests that role directly.

**Setup.**
- Legs: 2026 legs at 85–97c, rated umpire, tight quote. One YES floor per pitcher (2,591) and one NO ceiling per pitcher (3,716).
- Buckets: date × class × whole cent, keeping only buckets with at least 2 legs.
- Pick: the leg with the largest umpire lean toward that leg. The lean is −bz for YES and +bz for NO.
- Score: v = (hit_top − mean hit_others) − (p_top − mean p_others), date-clustered.
- The mean lean gap between the chosen leg and the rest is 1.17 SD of BUM, so the tie-break really does separate umpires.

| Tie-break key | All (n buckets 1,610) | YES floors (740) | NO ceilings (870) |
|---|---:|---:|---:|
| BUM lean | **+0.35 pp (SE 0.98)** | +0.06 (1.62) | +0.60 (1.10) |
| CSAE lean | +1.03 (0.89) | +0.43 (1.56) | +1.55 (1.09) |
| Random (hash of pitcher and game) | −1.16 (0.89) | −2.76 (1.37) | +0.20 (1.16) |

- The random key reaches |t| 2.0 on YES floors, so this design's noise floor is about ±1–3 pp.
- BUM sits well inside that noise. CSAE does slightly better, but CLA-634 already logged it as a null, and it is not independent of BUM (r −0.59).
- **The tie-break role is closed.** The prototype still writes `tiebreak_rank_shadow` with weight 0, so a 2027 forward test can be scored without re-plumbing.

---

## 5. The prototype: `stage_u2_ump_block.jq` (executed)

### 5.1 Input bundle

```json
{"cfg":   {"bum_mean":0.38545,"bum_sd":11.7413,"cut_lo":-4.4863,"cut_hi":4.7783,"max_width":0.05,
           "max_quote_age_s":900,"steam_flat_pp":1,"same_game_rho":0.043,"k_shift_per_sd":0.0162,"prot_yes_floor":0.96},
 "prior": [{"hp_ump_id":0,"ump_name":"...","bum100_shrunk":0.0,"qualified":true,"n_close":0,"csae_z":0.0,"seed_through":"2026-12-31"}],
 "assign":[{"game_pk":0,"hp_ump_id":0,"src":"statsapi_live|final_backfill","first_seen_utc":"...Z|null","changed":false}],
 "legs":  [{"ticket_id":"T1|null","ticker":"KXMLBKS-...","side":"yes|no","game_pk":0,"pitcher_id":0,"rung":0,"slate_date":"2027-04-02",
           "build_utc":"...Z|null","first_pitch_utc":"...Z","bid":0.0,"ask":0.0,"quote_ts_utc":"...Z","bid_6h":null,"ask_6h":null}]}
```

The parlay builder passes its candidate MLB strikeout legs with `ticket_id` set. The Dabble builder passes its slip legs with the slip id as `ticket_id`. The pre-bet audit reads `audit_line`.

### 5.2 Feature definitions (exact; all computed as of `build_utc`)

| Field | Definition |
|---|---|
| `mid_pre`, `width_pre` | (bid + ask)/2 if ask − bid ≤ 0.05 (+1e−6), else null; width = ask − bid |
| `mid_6h`, `steam_6h_pp`, `steam_dir` | The same for the T−6 h quote; steam = 100 × (mid_pre − mid_6h); up/down beyond ±1 pp, else flat (YES-mid terms) |
| `p_leg` | mid_pre for YES, 1 − mid_pre for NO. **The mid is the leg probability.** |
| `leg_class` | NO_QUOTE if p_leg is null; YES_FLOOR_85 / NO_CEILING_85 if p_leg ≥ 0.85; MID_BAND if the YES mid is in [0.25, 0.75]; else SHOULDER |
| `quote_age_s`, `requote_required` | build − quote_ts; re-quote if the mid is null, the age is unknown, or the age > 900 s |
| `prot_required`, `prot_yes_floor_ok` | true for every YES (*PROT mandatory); p_leg ≥ 0.96 standing *PROT floor check (INFO here; enforced by the existing rules) |
| `ump_flags` (in order) | NO_CLOCK, BUILT_AFTER_FIRST_PITCH, UNASSIGNED, BACKFILL_ONLY, ASSIGNMENT_TIME_UNKNOWN or ASSIGNMENT_AFTER_BUILD (first_seen ≥ build), UNQUALIFIED, LOOKAHEAD (seed_through ≥ slate_date) |
| `ump_usable_prebet` | `ump_flags` is empty |
| `ump_status` | UNASSIGNED, UNQUALIFIED, CHANGED or RATED |
| `bum_z`, `bum_tercile` | (bum100_shrunk − 0.38545)/11.7413; low if ≤ −4.4863, high if ≥ 4.7783 (frozen FBQ-822 cuts) |
| `pitcher_lean_z`, `bum_lean_toward_leg` | −bum_z; −bum_z × (+1 for YES, −1 for NO) |
| `csae_z`, `csae_toward_leg` | the umpire's frozen CSAE z; csae_z × side sign |
| `bum_k_shift_est` | −bum_z × 0.0162 K (the 2026 SD of the FBQ-822 isolated shift; T1 realisation about 1×) |
| `same_game_other_starter_in_ticket` | another leg in the same ticket on the same game_pk with a different pitcher_id (null when there is no ticket) |
| `same_game_pair_joint_lift_pp` | max over such partners of 100 × 0.043 × √(p q p′ q′) |
| `tiebreak_rank_shadow`, `tiebreak_bucket_n` | rank by lean (descending, then leg_key) inside date × class × floor(100·p_leg) among usable, fresh, 85c+ legs. **Weight 0.** |
| `bum_weight`, `action`, `parlay_action`, `dabble_action` | always 0 and "NONE" |
| `outcome_yes`, `graded_utc` | null; filled by the grader only |

Ticket row `cla710.mlb_ump_block.ticket.v2` fields:
- `n_mlb_k_legs`
- `n_ump_usable`
- `same_game_k_pairs` (Σ C(k, 2) of distinct pitchers per game)
- `max_pair_joint_lift_pp`
- `n_requote_required`
- `action "NONE"`

Audit line (one per MLB strikeout leg; it replaces the separate CLA-663 BUM and CLA-634 MLB06 lines):

```
MLB UMP INFO | ump=Cory Blaser bum=-4.50 z=-0.4161 ter=low csae_z=0.5224 | lean_to_leg=0.4161 | YES_FLOOR_85 p=0.925 steam6h=0.5 | status=RATED usable=false flags=BACKFILL_ONLY,ASSIGNMENT_TIME_UNKNOWN | same_game_pair=true | weight 0 action NONE
```

(As run, `bum=` prints unrounded; this is cosmetic and noted in the README.)

### 5.3 Unit tests (executed in jq; `golden_expect.jsonl` → `test_result.json`)

| Case | What it pins | Key expectations |
|---|---|---|
| C01 | usable low-BUM YES floor in ticket T1 | p 0.90, bum_z −0.7142, lean +0.7142, steam +3 up, age 60 s, *PROT required, prot_yes_floor_ok false (90c < 96c), pair lift 0.4192 pp, tie-break rank 1 of 2, action NONE |
| C02 | backfilled assignment first seen after build | flags BACKFILL_ONLY + ASSIGNMENT_AFTER_BUILD; unusable; unranked |
| C03 | missing build clock | NO_CLOCK; re-quote required; age null |
| C04 | seed built through the slate date | LOOKAHEAD |
| C05 | 6c width | mid null, NO_QUOTE, re-quote required |
| C06 | umpire posted after build | ASSIGNMENT_AFTER_BUILD |
| C07 | high-BUM NO ceiling | p 0.91, lean toward the NO leg +0.7337, CSAE toward the leg +0.8, steam −3 down, prot_required false |
| C08 | opposing starter of C01 in the same ticket | pair flag true, lift 0.4192 |
| C09 | unqualified umpire | status and flag UNQUALIFIED |
| C10 | built after first pitch | BUILT_AFTER_FIRST_PITCH |
| C11 | stale quote (1,200 s) with a usable umpire | re-quote required, **excluded from tie-break** |
| C12 | same 90c bucket as C01, opposite lean | rank 2 of 2 |
| C13 | no assignment row, mid-band leg | UNASSIGNED, MID_BAND |
| T1 / T2 | ticket rows | T1: 2 legs, 1 same-game pair, max lift 0.4192; T2: 1 leg, 0 pairs |

Result: `{"cases":15,"checks":102,"failed":[],"all_legs_action_none":true,"result":"PASS"}`.

### 5.4 Real-slate replay (2026-09-25, 200 legs from l663, synthetic ticket R1 of the six richest 85–97c YES floors)

| Variant | Usable | Ranked for tie-break | Flags | Ticket R1 |
|---|---:|---:|---|---|
| Honest (assignments backfilled, no posting time) | **0 / 200** | 0 | 183 BACKFILL_ONLY + ASSIGNMENT_TIME_UNKNOWN; 17 UNASSIGNED | 6 legs, 1 same-game pair (game 823409), lift 0.30 pp, 0 usable |
| Simulated posting clock (first seen 17:30Z; labelled synthetic) | 183 / 200 | 50 (45 in buckets of 2 or more) | 17 UNASSIGNED | 5 of 6 usable |

Leg classes: 76 MID_BAND, 69 SHOULDER, 34 NO_CEILING_85, 21 YES_FLOOR_85. Every leg has action NONE.

The honest variant is the binding fact: **no 2026 row can ever be pre-bet usable**. That is why every BUM forward test has to run on rows written live in 2027.

### 5.5 Python port (`cla710_ump_block.py`, never executed)

- It is a line-for-line port of the jq stage, with jq-compatible rounding (half away from zero) and number printing.
- `test_cla710_ump_block.py` asserts:
  - the 102 golden values;
  - the invariants (weight 0, action NONE);
  - that the re-quote leg is unranked;
  - the rounding;
  - field-by-field parity with `fixture_out.json` and both replay outputs.
- **Before any use**, run `python3 -m unittest research/claude_architect/reports/CLA-710_scripts/test_cla710_ump_block.py`.
- Minimal call:

```python
from cla710_ump_block import build
res = build(bundle)                 # {"legs": [...v2 rows...], "tickets": [...]}
for r in res["legs"]: print(r["audit_line"])   # INFO only
```

---

## 6. Leg-class impact

| Leg class | Effect of this pass |
|---|---|
| Protected star floors (*PROT YES strikeout floors) | none. Tie-break null (YES +0.06 pp, SE 1.62). The *PROT 96c+ check is carried as an INFO field; *PROT stays mandatory on every YES |
| Right-tail breakouts | none. BUM shift is about 0.018 K per SD in 2026 |
| NO strikeout ceilings | none. Same-game NO pairs are independent once the −0.8 pp class effect is allowed for. When the safer rung is capped, switch player; never tighten the rung |
| Independent extreme tail-total boosters | none. BUM is null against SBR totals (−0.28 ± 0.47 per run) and harmful or null on runs in every season. No MLB umpire input to boosters |
| Dabble 16-leg | none. `dabble_action` NONE; no side picks or swaps by umpire; opposing starters can share a slip; exactly 16 legs |
| Combo multiplier efficiency | same-game strikeout pairs couple at most about 0.4 pp (r 0.043). The pair lift is logged per ticket, with no correction applied |
| Pre-bet audit | one merged `MLB UMP INFO` line per leg; `ump_usable_prebet` false whenever the assignment posting time is unknown |
| Post-mortem | join on `leg_key` (ticker\|build_utc). `outcome_yes` comes from the grader. Ticket rows let a miss be attributed to a same-game pair |

---

## 7. Promotion and retirement (pre-registered; everything in CLA-663 §9 still applies)

Primary 2027 forward tests, run only on rows written live with `ump_usable_prebet = true`:

1. **Leg test (CLA-663 primary).**
   - Regress 85c+ hit − mid_pre on `bum_lean_toward_leg`, with date-clustered errors.
   - Promotion needs t ≥ 3.0 over the full season, the same sign in April–June and July–September, and a month-ahead ΔBrier win in at least 4 of 6 months.
2. **Realisation test (new).**
   - Season-ahead b on strikeouts per start using the FBQ-822 isolated shift.
   - Promotion needs b > 0 with t ≥ 3 **and** agreement with the 2025–2026 pooled value: |b_2027 − 0.67| / √(SE² + 1.40²) < 2. A single 2024-style spike does not count.
3. **Tie-break test (new).**
   - The T3 design on live rows. It must beat the random key by t ≥ 3.
   - Even then BUM would only rank equal legs: never a veto, boost, rung change, Dabble swap or stake change.
4. **Pair-coupling watch (descriptive, not promotable).**
   - Same-game strikeout residual r on live rows.
   - If r > 0.10 with t ≥ 3 over a full season, open a brief on a same-game strikeout pairing correction. The fix would be a pricing correction or a pair cap, decided by Blaine.

Every test variant goes into the multiple-testing ledger. The 2027 postseason stays the untouched holdout. **Blaine has to see it and say yes.**

Retirement:
- Retire the BUM × live/sharp line on **2027-11-15** if test 1 is below t 1 and test 2's b is below 1.5.
- Retire it at once if live-row coverage of `ump_usable_prebet` stays under 50% by 2027-06-01, because posting times would not be getting captured.

---

## 8. Maya red-team

- **Is the 2024 spike a leak?** The F1 fold trains on 2023 only (`fold_constants.F1.games_n` = 2,388, one season), and its BUM prior comes from earlier seasons. So the spike is out of sample.
  - I did not open the FBQ-822 code to confirm the prior's seed date. Treat that as unverified.
  - A leak would also be expected in F2 and F3, and they show nothing. Whichever way it went, the decision is the same: no promotion.
- **Selection of the 2024 result.** The 2024 result is the largest |t| in this brief (3.87). Its MSE twin (3.53) and tercile twin (3.86) are the same signal, not three findings.
  - This pass ran **about 46 tests**: T1 12, T1b 3, T2 10, T2k 6, T3 9, T4 4, pooled 2.
  - Bonferroni at that count needs |z| ≥ 3.06, so the 2024 cell passes inside this brief. It fails replication twice and fails the heterogeneity test.
  - Across the BUM family (CLA-199, 289, 387, 478, 570, 663, 710, more than 200 tests), it does not pass.
- **Count residual versus market residual in T2.** mu_base knows nothing about lineups, so its residual correlation (0.002) can understate the coupling the market leaves. That is why T2k uses Kalshi mids. The 0.043 is the right number for ticket construction, and it is small.
- **T3 overlap.** A leg can appear in only one bucket per class, and buckets are per date, so the pairs do not overlap. Date clustering covers the shared-slate shock. The random-key arm is the empirical noise floor, and it lands at |t| 2.0 on one subset. That is a reminder of how easily a 1-in-9 cell reaches |t| 2.
- **T4 pushes.** Pushes on whole-number lines score as misses, which puts the 47.0% over rate below the 50% price. That shifts the level, not the slope on the BUM shift. The "full model loses to the market" figure (t −4.0) partly reflects this and is not a BUM claim.
- **Proxy price.** Every Kalshi test scores mids, not asks. At 85c+ the ask sits about 1c above the mid, which moves no contrast. No EV claim is made.
- **Persistence.** The season-to-season BUM r falls from 0.715 to 0.619. With about 80 umpires (Fisher-z SE about 0.16) the fall is not significant. A 2026 prior is still at most about 0.6 correlated with the umpire's 2027 skill, which shrinks any real effect a further 40% before it reaches a leg.
- **Scope.** MLB only. No other sport is touched, and no soccer, tennis or UFC.

---

## 9. Multiple-testing ledger entry

`CLA-710, family MLB-BUM (catalog 1) x live/sharp pass 2, tests ~46, max favourable |t| 3.87 (2024 season-ahead K realisation; not replicated 2025/2026, Q p 0.025), tie-break null (+0.35 pp, SE 0.98), same-game coupling r 0.043 (descriptive), verdict NULL, promoted 0.`

Family total: CLA-199, 289, 387, 478, 570, 663 and 710 are all null. The CSAE sibling family is counted as the same umpire channel.

---

## 10. Owed (still not done)

1. Execute `test_cla710_ump_block.py` in a runner that allows `python3`. It should print OK for 5 tests.
2. Log plate-assignment `first_seen_utc` from the first Stats API officials read in 2027. Without it, `ump_usable_prebet` is false on every row (section 5.4).
3. Odds API MLB `pitcher_strikeouts` logging from opening day 2027. This needs a budget, and Blaine approves it first.
4. Optional: look in the FBQ-822 code for the seed date of the F1 prior, to settle the leak question in section 8.
