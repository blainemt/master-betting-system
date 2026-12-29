# CLA-449: Failure-mode and post-mortem review of the MLB umpire called-strike tendency (catalog MLB-06)

Claude Architect Worker 2, 2026-12-27 (22:32–22:55 PST). Research only: no bets, no RFQs, no production edits, no SQLite, no daemons touched. Every number below was computed with inline `jq` on the files listed in `CLA-449_scripts/README.md`. Python is refused in this runner, so the prototype in section 11 has not been executed. All data are 2026 MLB regular-season games (Mar 25 to Sep 27); nothing from the sealed Dec 27+ holdout was opened.

Roles: **Devon** built the counterfactuals in sections 4–8. **Maya**'s red-team is in section 14.

---

## 0. Verdict

1. **No placed ticket lost because of an umpire.** One of 2,284 rows in `data/real_kalshi_combos.jsonl` has MLB legs: a 9-leg moneyline combo on 2026-09-23 that went 6 of 9. Its three misses came from a pitcher-friendly umpire game, a neutral one and an unassigned one. Moneylines carry no signed umpire mechanism, because one zone applies to both teams' pitchers. Dabble entries, `leg_misses.jsonl` and `legs_causal_tags.jsonl` hold no MLB legs.
2. **On the paper panel the umpire explains about 2% of high-probability misses.** The panel is 2,037 graded 2026 Kalshi strikeout YES floors at 90c+ and 3,944 NO ceilings at 90c+. H-tier (hitter-friendly) games produced 3.4 floor misses above what the mid expected, out of 162 floor misses (2.1%). P-tier games produced about 6.5 excess NO-ceiling misses out of 263 (2.5%). Neither excess is statistically distinguishable from zero.
3. **Umpire vetoes lose tickets out of sample.** I ran ten veto/ticket-size cells on simulated daily 3- and 5-leg tickets. On the Mar–Jun train half they gained 7 tickets in total; on the Jul–Sep test half they lost 25 (8 cells negative, 1 zero, 1 positive). Leg-level gains against the mid look positive (+1.0 to +1.7 points, all below 1 SE), but they do not survive at ticket level. Each veto pushes out a high-mid leg, and the replacement's lower mid costs more than the umpire signal recovers.
4. **A fitted umpire probability shift makes Brier worse or equal** on all four leg classes in the chronological test (section 7). For NO ceilings the fitted slope even has the wrong sign. This is the seventh null for MLB-06 (after CLA-095, 170, 199, 216, 260 and 355).
5. **The failure that actually costs hit rate is not the umpire.** NO strikeout ceilings at 90c+ hit 0.7–1.0 points below their NO mid in every umpire tier: P −1.0, N −0.5, H −0.4, U0 +0.3, U1 −3.2. That gap is tier-independent, and it is the fix worth carrying (F4).
6. **The L355-U0 lead replicates in both halves but cannot be used.** Floors in games with no recorded plate-umpire assignment hit 96.5% against a 91.4% mid (115 legs, 4 misses against 9.9 expected, Poisson p 0.031). That is +3.2 points on the train half and +6.8 on the test half. The tag is a backfill artifact, not observable before the bet, and I found no mechanism: these games are not doubleheaders, not unusually early starts and not concentrated late in the season. Pre-register a pre-bet analog for 2027 as log-only.

**Recommended actions (all research and spec; nothing reaches live code without Blaine's yes):**
- Keep the umpire as a log-only tag. Never use it as a veto, selector, rung chooser or exposure cap.
- Add umpire and posting-time fields to the MLB pre-bet snapshot (F1, F6).
- Forbid umpire root-cause tags on moneyline and run-line legs (F2).
- Judge any veto by raw replacement hit rate on simulated tickets, not by hit − mid (F3).
- Carry a 1-point NO-ceiling haircut on MLB strikeout NO legs into 2027 paper tests (F4).

---

## 1. Scope, sources and constraints

| Item | Value |
|---|---|
| Sports in scope | MLB only. Plate-umpire called strikes exist only in baseball. NBA/NHL whistle effects were covered by CLA-427/435 and NFL has no analog, so no other sport is included. |
| Placed-ticket ledger | `data/real_kalshi_combos.jsonl` (2,284 rows; 1 MLB ticket) and `research/loss_autopsy/counterfactuals_all.jsonl` (20,430 rows; 3 MLB missed-leg rows, no MLB passed-winner rows) |
| Paper post-mortem panel | `CLA-355_scripts/st355.jsonl`: 4,423 starter rows of real 2026 Kalshi strikeout quotes (safe and tight YES floor, safe and tight NO ceiling) with results, plate umpire and frozen-seed `csae_z` |
| Umpire index | `csae_z`: shrunk called strikes above expected per plate game, standardised over qualified umpires and frozen at the 2025-12-31 seed, so it is leak-free for every 2026 game. Tier cuts at ±0.4307 SD (terciles of the seed distribution). |
| Leg classes at ask ≥ 0.90 | F (safe YES floor): 2,037 legs, 1,514 games, 179 dates, 84 umpires. T (tight floor): 2,037. C (safe NO ceiling): 3,944 legs, 2,279 games, 184 dates, 85 umpires. D (tight NO ceiling): 3,944. |
| Split | Chronological. Train = Mar 25–Jun 30, test = Jul 1–Sep 27. The single rule set (R1–R6, fixed tier thresholds) was written before either half was opened. |
| Inference | Date-clustered SEs throughout. "e" = mean(hit − mid) in percentage points. |
| Assumption | The replay assumes the plate umpire was known before each quote. No file records assignment posting times. This flatters the umpire, so the nulls are conservative. |

The safe and tight floors are the same rung on almost every starter, so F and T are nearly duplicates. The same holds for C and D at 90c, but not at 93c. I report both to stay comparable with CLA-355, and I treat them as one class when counting tests.

---

## 2. Placed-ticket post-mortem: the only MLB ticket

`KXMVECROSSCATEGORY-S20262329A4453E6-68983F1FB46`, slate 2026-09-23. It was backfilled from the Kalshi public history on 2026-12-01 and graded on 2026-12-08. Stake, P&L, leg asks and model fields are all null. The counterfactual rows say "entry price and model probability were not recorded".

| Leg (YES moneyline) | Result | Plate umpire | csae_z | Tier |
|---|---|---|---|---|
| MIL @ PHI → MIL | hit | Dan Bellino | −0.79 | H |
| TB @ NYY → NYY | hit | James Hoye | −0.31 | N |
| CLE @ BOS → BOS | hit | Paul Clemons | +0.41 | N |
| CIN @ ATL → ATL | hit | Derek Thomas | −1.78 | H |
| AZ @ COL → AZ | hit | Nestor Ceja | −0.36 | N |
| HOU @ SEA → SEA | hit | Marvin Hudson | +1.07 | P |
| MIA @ CHC → CHC | **miss** (MIA 3–2) | Vic Carapazza | +0.88 | P |
| LAA vs ATH → LAA | **miss** (ATH 7–3) | none recorded | — | U0 |
| SD @ LAD → LAD | **miss** (SD 5–1) | Ryan Additon | +0.09 | N |

**Two-sided counterfactual.** No umpire rule could have flagged these misses without also flagging hits. The one P-tier miss (CHC) sits beside a P-tier hit (SEA). A moneyline has no signed umpire effect: a wider zone helps both starters, so the expected change in win probability is zero to first order. The existing root-cause label (`model_market_disagreement / unmodeled`) is right. The real audit failure is that no price, model probability or Protected Picks flag was recorded, so the ticket cannot be scored. These are game-winner legs, not player props, so the `*PROT` YES rule does not apply to them.

---

## 3. Paper post-mortem universe

There is only one placed MLB ticket, so the failure-mode question has to be answered on the graded quotes the bot could have used. These are real 2026 Kalshi strikeout legs at the 90c+ prices that live tickets anchor on (`*PROT` YES floors and NO ceilings). Every leg below is a real pre-game quote with a settled outcome.

**Calibration of the mid by tier (ask ≥ 0.90; `res_a_inventory.jsonl`)**

| Class | Tier | n | Hit % | Mid % | e (pts) | SE | Misses |
|---|---|---|---|---|---|---|---|
| F floor YES | all | 2,037 | 92.0 | 91.5 | +0.6 | 0.6 | 162 |
| | P | 653 | 92.5 | 91.5 | +1.0 | 1.0 | 49 |
| | N | 596 | 91.9 | 91.5 | +0.4 | 1.1 | 48 |
| | H | 612 | 90.8 | 91.4 | −0.6 | 1.1 | 56 |
| | U0 | 115 | 96.5 | 91.4 | +5.1 | 1.6 | 4 |
| | U1 | 58 | 93.1 | 91.2 | +1.9 | 3.3 | 4 |
| C ceiling NO | all | 3,944 | 93.3 | 94.0 | −0.7 | 0.4 | 263 |
| | P | 1,182 | 93.0 | 94.0 | −1.0 | 0.7 | 83 |
| | N | 1,195 | 93.6 | 94.0 | −0.5 | 0.6 | 77 |
| | H | 1,199 | 93.7 | 94.0 | −0.4 | 0.7 | 76 |
| | U0 | 226 | 94.2 | 94.0 | +0.3 | 1.5 | 13 |
| | U1 | 138 | 90.6 | 93.8 | −3.2 | 2.3 | 13 |
| D ceiling NO (tight) | all | 3,944 | 91.2 | 92.2 | −1.0 | 0.4 | 348 |
| | P / N / H | 1,182 / 1,195 / 1,199 | 91.1 / 91.2 / 91.4 | 92.1 / 92.1 / 92.3 | −1.0 / −0.9 / −0.8 | 0.8 / 0.7 / 0.8 | 105 / 105 / 103 |

At ask ≥ 0.93 the umpire direction is cleaner but thinner:

| Cell | n | e (pts) | SE |
|---|---|---|---|
| F, P tier | 335 | +0.8 | 1.3 |
| F, H tier | 290 | −1.5 | 1.6 |
| D, P tier | 526 | −1.4 | 1.1 |
| D, H tier | 557 | +1.5 | 0.9 |

The P − H gaps are +2.3 points on floors (z about 1.1) and −2.9 on tight NO ceilings (z about 2.0). This is one cell of more than 40, and the walk-forward in sections 5–7 does not hold it up.

---

## 4. Miss inventory and attribution

Excess misses in a tier are observed misses minus Σ(1 − mid) over that tier's legs.

| Class (ask ≥ 0.90) | Tier | Observed misses | Expected from mid | Excess |
|---|---|---|---|---|
| F floor | H (adverse) | 56 | 52.6 | **+3.4** |
| | P (favourable) | 49 | 55.5 | −6.5 |
| | N | 48 | 50.7 | −2.7 |
| | U0 / U1 | 4 / 4 | 9.9 / 5.1 | −5.9 / −1.1 |
| C NO ceiling | P (adverse) | 83 | 70.9 | +12.1 |
| | N | 77 | 71.7 | +5.3 |
| | H (favourable) | 76 | 71.9 | +4.1 |
| | U1 | 13 | 8.6 | +4.4 |

- **Floors.** Excess misses in adverse-umpire games are 3.4 of 162 (2.1%), well inside noise (SE of the H-tier e is 1.1 points, about ±6.7 misses).
- **NO ceilings.** Every tier misses more than the mid predicts. Only the P excess beyond the N/H average (−0.45 points) can plausibly be the umpire: (1.0 − 0.45) / 100 × 1,182 = **6.5 misses of 263 (2.5%)**. The other roughly 17 excess misses come from a tier-independent NO-ceiling gap (F4).
- **Same-game dependence.** CLA-355 showed that floor pairs from opposing starters do not correlate positively in extreme-umpire games (−0.073), so the umpire does not create correlated ticket busts.

---

## 5. Two-sided leg counterfactuals (`res_b_veto_cf.jsonl`)

Each rule vetoes legs. "Rescued" counts the vetoed legs that missed. "Passed" counts the vetoed legs that won. "Gain" is e(kept) − e(vetoed) in points; it is positive when the veto removed legs that underperformed their mid.

| Rule | Definition | Half | Vetoed (share) | Rescued / passed | e vetoed (SE) | e kept (SE) | Gain |
|---|---|---|---|---|---|---|---|
| R1 | Floor in H tier | train | 285 (30.7%) | 26 / 259 | −0.5 (1.6) | +1.8 (1.1) | +2.4 |
| | | **test** | 327 (29.5%) | 30 / 297 | −0.6 (1.5) | +0.4 (0.9) | **+1.0** |
| R2 | Floor, z ≤ −1 | train | 162 (17.4%) | 17 / 145 | −1.9 (2.2) | +1.7 (1.0) | +3.7 |
| | | **test** | 181 (16.3%) | 18 / 163 | −1.3 (2.4) | +0.4 (0.9) | **+1.7** |
| R3 | NO ceiling in P tier | train | 1,184 (29.1%) | 86 / 1,098 | −0.5 (0.9) | −1.0 (0.6) | −0.5 |
| | | **test** | 1,180 (30.9%) | 102 / 1,078 | −1.5 (1.1) | −0.5 (0.7) | **+1.1** |
| R4 | NO ceiling, z ≥ 1 | train | 484 (11.9%) | 29 / 455 | +0.8 (1.4) | −1.1 (0.6) | −1.9 |
| | | **test** | 460 (12.0%) | 42 / 418 | −1.9 (2.1) | −0.6 (0.7) | **+1.3** |
| R5 | NO ceiling, U1 umpire | train | 130 (3.2%) | 15 / 115 | −4.6 (3.8) | −0.7 (0.6) | +3.9 |
| | | **test** | 146 (3.8%) | 14 / 132 | −2.4 (3.0) | −0.7 (0.6) | **+1.7** |
| R6 | Floor, unrated (U0/U1/X) | train | 81 (8.7%) | 4 / 77 | +3.7 (2.2) | +0.9 (1.0) | −2.8 |
| | | **test** | 95 (8.6%) | 5 / 90 | +3.4 (2.1) | −0.2 (0.8) | **−3.5** |

These are ask-≥-0.90 rows; the ≥0.93 rows are in the file and tell the same story. Test-half z-scores (gain ÷ √(SE_v² + SE_k²)): R1 0.57, R2 0.66, R3 0.77, R4 0.59, R5 0.56. None reaches 1. R3 and R4 flip sign between halves. Each rule passes roughly 9 winners for every miss it rescues, which is simply the 90c+ base rate. A veto helps only if the replacement leg beats about 90.8% raw, and section 6 shows the replacements do not.

---

## 6. Ticket-level counterfactuals (`res_c_tickets.jsonl`)

**Construction.** For each date, take eligible legs at ask ≥ 0.90 (one per game, the highest mid), then form a 3- or 5-leg ticket from the top mids. The veto variant removes vetoed legs first and refills from the next-highest mids. The ticket hits if every leg hits. "Return per $1" is the hit × 1/∏ask proxy. It ignores fees and Kalshi's combo pricing, so read it only as a comparison between arms.

| Class, k | Rule | Half | Tickets | Changed tickets | Base hits (rate) | Veto hits (rate) | Δ tickets | Return per $1, base → veto |
|---|---|---|---|---|---|---|---|---|
| Floor, 3 | R1 | train | 75 | 42 | 67 (89.3%) | 66 (88.0%) | −1 | 1.042 → 1.045 |
| | | test | 82 | 47 | 65 (79.3%) | 61 (74.4%) | **−4** | 0.938 → 0.893 |
| Floor, 3 | R2 | train | 77 | 29 | 69 (89.6%) | 70 (90.9%) | +1 | 1.048 → 1.070 |
| | | test | 82 | 33 | 65 (79.3%) | 63 (76.8%) | **−2** | 0.938 → 0.915 |
| Floor, 5 | R1 | train | 55 | 42 | 38 (69.1%) | 39 (70.9%) | +1 | 0.915 → 0.965 |
| | | test | 66 | 53 | 44 (66.7%) | 43 (65.2%) | **−1** | 0.907 → 0.907 |
| Floor, 5 | R2 | train | 62 | 35 | 44 (71.0%) | 48 (77.4%) | +4 | 0.946 → 1.047 |
| | | test | 75 | 41 | 49 (65.3%) | 49 (65.3%) | **0** | 0.888 → 0.900 |
| NO ceiling, 3 | R3 | train | 95 | 59 | 78 (82.1%) | 81 (85.3%) | +3 | 0.865 → 0.907 |
| | | test | 83 | 62 | 77 (92.8%) | 74 (89.2%) | **−3** | 1.006 → 0.982 |
| NO ceiling, 3 | R4 | train | 96 | 28 | 79 | 80 | +1 | 0.868 → 0.881 |
| | | test | 84 | 27 | 78 (92.9%) | 77 (91.7%) | **−1** | 1.007 → 0.999 |
| NO ceiling, 3 | R5 | train | 97 | 6 | 79 | 79 | 0 | 0.859 → 0.859 |
| | | test | 85 | 6 | 78 (91.8%) | 76 (89.4%) | **−2** | 0.996 → 0.971 |
| NO ceiling, 5 | R3 | train | 88 | 70 | 69 (78.4%) | 66 (75.0%) | −3 | 0.871 → 0.853 |
| | | test | 81 | 73 | 68 (84.0%) | 61 (75.3%) | **−7** | 0.989 → 0.911 |
| NO ceiling, 5 | R4 | train | 93 | 44 | 71 | 72 | +1 | 0.850 → 0.869 |
| | | test | 82 | 39 | 69 (84.1%) | 63 (76.8%) | **−6** | 0.992 → 0.909 |
| NO ceiling, 5 | R5 | train | 93 | 14 | 71 | 71 | 0 | 0.850 → 0.852 |
| | | test | 83 | 17 | 69 (83.1%) | 70 (84.3%) | **+1** | 0.980 → 0.995 |

**Totals.** Train +7 tickets; **test −25 tickets** (8 of 10 cells negative). The cells share days, so they are not independent, but the direction is unambiguous.

**In dollars.** On a $10 three-leg floor ticket in the test half, the proxy return falls from $9.38 to $8.93 under R1 and to $9.15 under R2.

**Why leg gains do not transfer.** Vetoes remove top-mid legs. The expected ticket probability (product of mids) drops by 0.4–1.8 points at k = 3 and 0.9–2.1 points at k = 5 (`exp_mid` fields). The leg-level umpire signal (+1 to +1.7 points against the mid, below 1 SE) does not recover that, and it reversed in the test half. This is the same "switch-player costs price, not accuracy" pattern seen in CLA-268, and the reason behind fix F3.

---

## 7. Chronological calibration and Brier check (`res_d_brier_wf.jsonl`)

Fit `b = Σ(y − mid)·z / Σz²` on train-half rated legs, then score `p2 = clip(mid + b·z, 0.01, 0.995)` on the test half. Unrated legs keep the mid.

| Class | Fitted b (pts per SD) | Mechanism sign expected | Test n | Brier, mid | Brier, mid + b·z | Δ (×10⁻⁵) | SE (×10⁻⁵) |
|---|---|---|---|---|---|---|---|
| F floor | +1.3 | + | 1,108 | 0.07713 | 0.07716 | +3 (worse) | 18 |
| T floor | +1.3 | + | 1,108 | 0.07714 | 0.07718 | +4 (worse) | 19 |
| C NO ceiling | +0.3 | − | 1,911 | 0.06495 | 0.06495 | 0 | 3 |
| D NO ceiling | +0.7 | − | 1,911 | 0.08007 | 0.08010 | +3 (worse) | 9 |

The mid is the leg probability. The fitted NO-ceiling slope has the wrong sign: a pitcher-friendly umpire should lower NO-ceiling hit rates, so b should be negative, yet the fit came out positive, which marks it as noise. CLA-355's month-ahead walk-forward reached the same verdict on all five classes. Mechanism-size priors (CLA-095/170/199) put the true effect at 0.15–0.5 points per SD on a strikeout 2+ floor, which would need tens of seasons to detect at the leg level.

---

## 8. Follow-through on the L355-U0 lead

| Cut | Legs | Misses | Hit % | Mid % | e (pts) |
|---|---|---|---|---|---|
| All floors in U0 games | 115 (82 games, 61 dates) | 4 (9.9 expected) | 96.5 | 91.4 | +5.1 (SE 1.6) |
| Train half | 56 (40 games, 27 dates) | 3 | 94.6 | 91.4 | +3.2 |
| Test half | 59 (42 games, 34 dates) | 1 | 98.3 | 91.5 | +6.8 |
| U0 NO ceilings (C) | 226 | 13 | 94.2 | 94.0 | +0.3 |

**Mechanism probes, all negative.**
- **Rating mix.** U0 is 135 of 2,375 games (5.7%), with the flag `NO_ASSIGNMENT` from the final backfill.
- **Start times.** 29% start before 16:00 ET, against 25% of rated games.
- **Season timing.** 14% fall in September, against 15% of rated games.
- **Doubleheaders.** There are no doubleheader pairs in either group.
- **Ceilings.** The ceiling side shows nothing, whereas an umpire effect would move both sides.

**Significance.** Poisson P(≤ 4 misses | 9.9) = 0.031 before correction. It fails a Bonferroni correction over the roughly 50 MLB-06 cells across CLA-355 and this brief (threshold 0.001).

**Verdict.** Lead only. "No assignment in the final backfill" cannot be known before first pitch. The closest pre-bet analog is "assignment not yet posted when the quote was taken", and it has to be logged forward in 2027 before anyone can test it (section 12, field `ump_posted_before_quote`).

---

## 9. What would have raised ticket hit rates: fixes, ranked

| # | Fix | Type | Evidence | Expected effect |
|---|---|---|---|---|
| F1 | MLB pre-bet snapshot must record `hp_umpire_id`, `ump_posted_utc`, `ump_z`, `ump_tier`, leg ask/bid/mid and the Protected Picks flag | Audit spec | The one placed MLB ticket has null prices, stake and model fields (section 2) | Makes every future MLB post-mortem scoreable; no hit-rate change |
| F2 | The root-cause classifier may tag `umpire_adverse` only on strikeout, walk, outs and total legs with a mechanism-signed adverse z of 1 or more. Never on moneyline or run-line legs. | Post-mortem rule | Moneylines have no signed mechanism (section 2) | Prevents false attributions that would steer research |
| F3 | Evaluate any leg veto on simulated tickets with raw replacement hit, not on hit − mid | Method | Leg gains of +1.0 to +1.7 became −25 tickets (sections 5–6) | Stops promotion of vetoes that cost price |
| F4 | For 2027 paper tests, haircut MLB strikeout NO ceilings at 90–96c by 1.0 point against the NO mid when ranking | Paper-test candidate | NO ceilings −0.7 (C) and −1.0 (D) points in every tier, SE 0.4 (section 3); matches CLA-095 (0.9–3.1 below the derived ask) | About +1 point per NO-ceiling leg in rank quality; must pass the forward gates in section 13 |
| F5 | Keep the umpire as a log-only tag (lint code `MLB06_INFO`); no veto, selector, rung chooser or cap | Governance | Seven nulls, wrong-sign NO fit, test −25 tickets | Avoids losing about 2–9 tickets per 80 |
| F6 | Pre-register U0 → `ump_posted_before_quote = false` as a forward shadow cell for 2027 | Forward test | Section 8 | Unknown; log only |

**Dabble (exactly 16 legs).** No MLB legs appear in any graded Dabble entry, and the MLB season resumes in late March 2027. When MLB props return, rank Dabble legs by mid with the NO-ceiling haircut (F4). The umpire tag stays out of the ranking. A 16-leg slip at a 92% average leg rate has a 26.4% chance of a clean hit; a sub-0.5-point umpire term changes that by less than 2% relative, which is far below the noise in the 2026 evidence.

**Kalshi.** Every MLB YES player prop must be a `*PROT` market with Protected Picks on. CLA-296 and CLA-394 found that `*PROT` YES legs under 96c underperform, and that remains the binding rule, not the umpire. If a safer strikeout rung is at its exposure cap, switch to another starter; do not tighten the rung. CLA-306 and CLA-351 showed that switching players beats a tighter rung.

---

## 10. Feature definitions (for the shadow log only)

| Field | Definition |
|---|---|
| `hp_umpire_id` | Plate umpire from MLB Stats API `GET /api/v1/game/{gamePk}/boxscore` → `officials[]` where `officialType == "Home Plate"` (or `/feed/live` → `liveData.boxscore.officials`) |
| `ump_posted_utc` | First poll time at which `hp_umpire_id` was non-null. Poll every 15 minutes from T−6 h. |
| `ump_posted_before_quote` | `ump_posted_utc ≤ quote_ts` |
| `csae_pg` | For each prior plate game g: Σ over taken pitches of (called_strike − p_cs), where p_cs is the league called-strike probability from a count-class × edge-distance curve fitted on prior seasons only. Count classes: two strikes, three balls, other; test two strikes first. |
| `csae_pg_shrunk` | Σ_g csae_pg / (n_games + 9), using games strictly before the slate date (shrinkage k = 9 from CLA-095) |
| `ump_z` | (`csae_pg_shrunk` − mean) / SD over umpires with ≥ 20 prior plate games, using the prior-season seed distribution |
| `ump_tier` | P if z ≥ 0.4307; H if z ≤ −0.4307; N otherwise; U0 if no assignment; U1 if fewer than 20 prior games |
| `mech_sign` | +1 for YES strikeout floors, NO walk ceilings and NO total overs; −1 for NO strikeout ceilings, YES walk floors and NO total unders; 0 for moneyline and run line |
| `signed_z` | `mech_sign × ump_z`. Negative values mean the umpire works against the leg. |

---

## 11. Prototype (Python; not executed in this runner)

```python
"""cla449_ump_postmortem.py - shadow tagger and post-mortem attributor for MLB-06.
Research prototype. Never imported by live code. Reads only pre-bet snapshot rows."""
from dataclasses import dataclass
from typing import Optional

P_CUT, H_CUT, MIN_GAMES, ADVERSE_Z = 0.4307, -0.4307, 20, -1.0
MECH = {("pitcher_k", "yes"): 1, ("pitcher_k", "no"): -1,
        ("pitcher_bb", "no"): 1, ("pitcher_bb", "yes"): -1,
        ("game_total_over", "no"): 1, ("game_total_over", "yes"): -1,
        ("moneyline", "yes"): 0, ("moneyline", "no"): 0,
        ("run_line", "yes"): 0, ("run_line", "no"): 0}

@dataclass
class Leg:
    leg_key: str; game_pk: int; market: str; side: str
    mid: float; ask: float; quote_ts: str
    hp_umpire_id: Optional[int]; ump_posted_utc: Optional[str]
    ump_z: Optional[float]; ump_games_prior: Optional[int]

def tier(leg: Leg) -> str:
    if leg.hp_umpire_id is None:
        return "U0"
    if leg.ump_games_prior is None or leg.ump_games_prior < MIN_GAMES or leg.ump_z is None:
        return "U1"
    return "P" if leg.ump_z >= P_CUT else "H" if leg.ump_z <= H_CUT else "N"

def shadow_tag(leg: Leg) -> dict:
    t = tier(leg)
    sign = MECH.get((leg.market, leg.side), 0)
    posted = (leg.ump_posted_utc is not None and leg.quote_ts is not None
              and leg.ump_posted_utc <= leg.quote_ts)      # ISO-8601 UTC strings compare correctly
    signed = sign * leg.ump_z if (t in ("P", "N", "H") and sign != 0) else None
    return {"schema_version": "cla449.mlb06.shadow.v1", "leg_key": leg.leg_key,
            "game_pk": leg.game_pk, "ump_tier": t, "mech_sign": sign, "signed_z": signed,
            "ump_posted_before_quote": posted, "p_used": leg.mid,   # the mid stays the probability
            "action": "LOG_ONLY", "lint": "MLB06_INFO"}

def postmortem_attribution(tag: dict, hit: int) -> Optional[str]:
    """Called only on settled legs. Adds a sub-tag; never changes the root cause."""
    if hit == 1 or tag["mech_sign"] == 0 or tag["signed_z"] is None:
        return None
    if not tag["ump_posted_before_quote"]:
        return "umpire_unknown_at_quote"
    return "umpire_adverse" if tag["signed_z"] <= ADVERSE_Z else None

def ticket_counterfactual(day_legs, k, veto):
    """Section-6 simulator: one leg per game, top-k by mid; veto variant refills from the next mids."""
    def pick(legs):
        best = {}
        for l in sorted(legs, key=lambda l: (-l["mid"], l["ask"], l["pid"])):
            best.setdefault(l["gp"], l)
        return sorted(best.values(), key=lambda l: (-l["mid"], l["ask"], l["gp"]))[:k]
    pool = [l for l in day_legs if not veto(l)]
    if len({l["gp"] for l in pool}) < k:
        return None
    base, alt = pick(day_legs), pick(pool)
    return {"base_hit": min(l["y"] for l in base), "veto_hit": min(l["y"] for l in alt),
            "swapped": sum(1 for l in base if veto(l))}
```

Unit expectations, from the section 2 and 6 data:
- `postmortem_attribution` returns `None` for all three missed moneylines on 2026-09-23, because `mech_sign` is 0.
- `ticket_counterfactual` reproduces the `res_c_tickets.jsonl` test counts: for floor k = 3 under R1, base 65 and veto 61 hits over 82 tickets.

---

## 12. Shadow-output schema (`cla449.mlb06.shadow.v1`, one JSON line per MLB leg quoted)

| Field | Type | Notes |
|---|---|---|
| `schema_version` | string | `cla449.mlb06.shadow.v1` |
| `generated_at_utc` | string | Must be ≤ `quote_ts` (fail closed when null; CLA-260 found the null-clock pass-through trap) |
| `leg_key`, `ticker`, `game_pk`, `slate_date` | string/int | |
| `market`, `side`, `rung` | string/int | |
| `prot_required`, `prot_market` | bool | True for every YES player prop; `prot_market` must be true or the lint blocks |
| `mid`, `ask`, `bid`, `width`, `quote_ts` | number/string | |
| `hp_umpire_id`, `ump_posted_utc`, `ump_posted_before_quote` | int/string/bool | |
| `ump_z`, `ump_games_prior`, `ump_tier`, `mech_sign`, `signed_z` | | |
| `p_used` | number | Always equals `mid` |
| `action` | string | Always `LOG_ONLY` |
| `lint` | string | `MLB06_INFO` |
| `outcome`, `settled_at_utc`, `pm_subtag` | | Filled at settlement by `postmortem_attribution` |

---

## 13. Promotion and retirement criteria

All of the following are required before any umpire term affects a ticket, and then only after Blaine has reviewed it and said yes:

1. Pre-registered forward test on 2027 legs quoted after `ump_posted_utc`. The slope of (hit − mid) on `signed_z` over 90c+ floors and NO ceilings must have a date-clustered **t ≥ 3.0**.
2. Section-6 ticket simulator on forward data: veto or tilt arm ≥ baseline in tickets won in **each** of two consecutive months, using raw replacement (F3).
3. Brier improvement over the mid with a date-clustered t ≥ 3.0, and the fitted sign matches `mech_sign` on both floors and ceilings.
4. Every look counts in the multiple-testing ledger. One untouched holdout month stays unopened until gates 1–3 pass.
5. Paper-test on single contracts first.

**Retirement.** Retire MLB-06 entirely if the forward t is below 1 on 2027-11-15 (same date as CLA-355). Retire the F6 U0-analog cell if it is below +1 point against the mid after 300 legs.

**F4 (NO-ceiling haircut) gate.** Forward 2027 NO strikeout ceilings at 90–96c must hit below their NO mid with t ≥ 3.0 before the haircut is proposed to Blaine.

---

## 14. Maya (red-team) audit

- **Leakage.** `csae_z` is frozen at the 2025-12-31 seed, so it cannot leak into 2026. The bias runs the other way: a frozen seed ignores in-season drift and the 2026 challenge system, which could understate a real effect. CLA-355's as-of tests reached the same null, so this does not change the verdict.
- **Posting time.** The replay assumes the umpire was known at quote time. Any real effect would therefore be smaller, which strengthens the null.
- **Overlap.** The F/T and C/D classes overlap almost completely at 90c, and the ten ticket cells share days. I count them as about 4 independent looks, not 10. The test-half −25 total is still 8 of 10 cells negative.
- **Ticket proxy.** 1/∏ask is not Kalshi's combo price and ignores fees. Δ tickets won is the primary metric and does not depend on price.
- **Selection.** The safe rung is the one at ask ≥ 0.90 per starter. Every arm uses the same supply, so arm comparisons are fair. Absolute hit rates are not live-ticket rates.
- **Multiple testing.** This brief adds 39 looks: 24 leg cells (6 rules × 2 thresholds × 2 halves), 10 ticket cells, 4 Brier fits and 1 U0 follow-through. The best uncorrected test-half statistic is U0 at p 0.031, so nothing survives.
- **Earlier-attempt provenance.** `st355.jsonl` was built by an earlier CLA-355 attempt. CLA-355 re-verified it against the source (4,020 of 4,020 z values and 4,423 of 4,423 umpire ids match), and I used it as is.

## 15. Multiple-testing ledger entry (for transcription; I did not write to the ledger file)

```
{"brief":"CLA-449","family":"MLB-06 umpire called-strike","date":"2026-12-27","looks":39,"best_uncorrected":"U0 floors p=0.031","promoted":0,"verdict":"null; log-only; seventh null","holdout_touched":false}
```

## Appendix A: exact programs

Inventory (`res_a`):
```
jq -s -c 'def cl: (length) as $n | (map(.y - .mid) | add / $n) as $mu | (group_by(.d) | map(map(.y - .mid - $mu) | add) ) as $g | ($g|length) as $G | {n:$n, hit:((map(.y)|add/$n*1000|round)/10), mid:((map(.mid)|add/$n*1000|round)/10), e:(($mu*1000|round)/10), se:(((($g|map(.*.)|add) * $G/($G-1)) | sqrt / $n * 1000 | round)/10), miss:(map(select(.y==0))|length)}; [0.85,0.90,0.93] as $T | [ $T[] as $t | ("F","T","C","D") as $c | map(select(.cls==$c and .ask >= $t and .mid != null)) | . as $L | {t:$t, cls:$c, all:($L|cl)} + ( ["P","N","H","U0","U1"] | map(. as $k | {key:$k, value:($L|map(select(.tier==$k)) | if length>1 then cl else {n:length} end)}) | from_entries) ] | .[]' research/claude_architect/reports/CLA-449_scripts/legs449.jsonl
```

Veto counterfactual (`res_b`):
```
jq -s -c 'def cl: (length) as $n | if $n < 2 then {n:$n} else (map(.y - .mid) | add / $n) as $mu | (group_by(.d) | map(map(.y - .mid - $mu) | add)) as $g | ($g|length) as $G | {n:$n, miss:(map(select(.y==0))|length), hit:((map(.y)|add/$n*1000|round)/10), e:(($mu*1000|round)/10), se:(((($g|map(.*.)|add) * $G/($G-1)) | sqrt / $n * 1000 | round)/10)} end; def isv($id): if $id=="R1" then .tier=="H" elif $id=="R2" then (.z != null and .z <= -1) elif $id=="R3" then .tier=="P" elif $id=="R4" then (.z != null and .z >= 1) elif $id=="R5" then .tier=="U1" else (.tier=="U0" or .tier=="U1" or .tier=="X") end; def cls($id): if ($id=="R1" or $id=="R2" or $id=="R6") then ["F"] else ["C","D"] end; . as $all | [ (0.90, 0.93) as $t | ("train","test") as $sp | ("R1","R2","R3","R4","R5","R6") as $r | $all | map(select(.ask >= $t and .mid != null and (.cls as $c | cls($r) | index($c)) and (if $sp=="train" then .m < "2026-07" else .m >= "2026-07" end))) | . as $L | ($L | map(select(isv($r)))) as $V | ($L | map(select(isv($r)|not))) as $K | {t:$t, sp:$sp, rule:$r, vet:($V|cl), kept:($K|cl), share:((($V|length)/($L|length)*1000|round)/10), gain_pts:(((($K|map(.y-.mid)|add)/($K|length)) - (if ($V|length)>0 then ($V|map(.y-.mid)|add)/($V|length) else 0 end))*1000|round/10)} ] | .[]' research/claude_architect/reports/CLA-449_scripts/legs449.jsonl
```

Ticket simulator (`res_c`):
```
jq -s -c 'def isv($id): if $id=="R1" then .tier=="H" elif $id=="R2" then (.z != null and .z <= -1) elif $id=="R3" then .tier=="P" elif $id=="R4" then (.z != null and .z >= 1) elif $id=="R5" then .tier=="U1" else false end; def pick($k): group_by(.gp) | map(sort_by(-.mid, .ask, .pid)[0]) | sort_by(-.mid, .ask, .gp) | .[0:$k]; def tk: {hit:(map(.y)|min), pask:(map(.ask)|reduce .[] as $a (1; . * $a)), pmid:(map(.mid)|reduce .[] as $a (1; . * $a))}; def sm: {hr:((map(.hit)|add)/length*1000|round/10), hits:(map(.hit)|add), exp_mid:((map(.pmid)|add)/length*1000|round/10), ret:((map(.hit / .pask)|add)/length*1000|round/1000)}; . as $all | [ ("F","C") as $c | (3,5) as $k | (if $c=="F" then ["R1","R2"] else ["R3","R4","R5"] end)[] as $r | ("train","test") as $sp | $all | map(select(.cls==$c and .ask >= 0.90 and .mid != null and (if $sp=="train" then .m < "2026-07" else .m >= "2026-07" end))) | group_by(.d) | map(. as $D | ($D | map(select(isv($r)|not))) as $P | select(($P|group_by(.gp)|length) >= $k) | ($D|pick($k)) as $B | ($P|pick($k)) as $A | {b:($B|tk), a:($A|tk), sw:($B|map(select(isv($r)))|length)}) | {cls:$c, k:$k, rule:$r, sp:$sp, tickets:length, tickets_changed:(map(select(.sw>0))|length), swapped:(map(.sw)|add), base:(map(.b)|sm), veto:(map(.a)|sm), changed_base_hits:(map(select(.sw>0)|.b.hit)|add), changed_veto_hits:(map(select(.sw>0)|.a.hit)|add)} ] | .[]' research/claude_architect/reports/CLA-449_scripts/legs449.jsonl
```

Brier check (`res_d`):
```
jq -s -c '. as $all | [ ("F","T","C","D") as $c | $all | map(select(.cls==$c and .ask >= 0.90 and .mid != null)) | (map(select(.m < "2026-07" and .z != null))) as $Tr | (map(select(.m >= "2026-07"))) as $Te | ($Tr | (map((.y - .mid) * .z)|add) / (map(.z*.z)|add)) as $b | ($Te | map(. + {p2: (if .z == null then .mid else ([0.995, ([0.01, .mid + $b * .z]|max)]|min) end)})) as $E | ($E | map(((.y - .p2)*(.y - .p2)) - ((.y - .mid)*(.y - .mid)))) as $dd | ($E | group_by(.d) | map(map(((.y - .p2)*(.y - .p2)) - ((.y - .mid)*(.y - .mid))) | add)) as $g | {cls:$c, b_pts_per_sd:($b*1000|round/10), n_test:($E|length), brier_mid:(($E|map((.y-.mid)*(.y-.mid))|add/length)*100000|round/100000), brier_shift:(($E|map((.y-.p2)*(.y-.p2))|add/length)*100000|round/100000), dd_mean_e5:(($dd|add/length)*100000|round/1), dd_se_e5:((($g|map(.*.)|add)|sqrt)/($E|length)*100000|round/1)} ] | .[]' research/claude_architect/reports/CLA-449_scripts/legs449.jsonl
```
