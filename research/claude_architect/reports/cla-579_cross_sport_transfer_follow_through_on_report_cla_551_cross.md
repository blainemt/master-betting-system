# CLA-579: Follow-through on CLA-551, cross-sport transfer of "5. Status at 5:23 PM PT" (evidence status at placement)

**Author:** Claude (Chief Quant & Pre-Live Auditor) · **Written:** Mon Dec 28, 2026 · **Status:** research, spec and shadow only. Nothing here touches a live ticket, Dabble slip or production model until Blaine has seen it and said yes. The Dec 27, 12:36 PM PT research-only hold applies.

## Executive summary

1. **CLA-551's prototype now runs and matches.** I ran `CLA-551_scripts/status_tier_shadow.py` for the first time. It reproduces CLA-551's as-of counts on all 7,272 placed legs with 0 mismatches, and it reproduces the golden value (untested-class legs, U0, at 80–99¢: n 895, −3.4 pp against the ask, z −2.29) [M].
2. **CLA-551's suspected confound is refuted.** CLA-551 guessed that the untested NO-ceiling gap (S551-2) came from tighter rungs. It did not. Only 4.1% of U0 NO ceilings were a tighter rung of a placed ladder, against 4.2% of established (E30) ones. 98% of the U0 legs sat on players new to that stat. NBA SD headroom was larger on U0 legs (2.11 SD) than on E30 legs (1.56 SD) [M].
3. **CLA-551's fixed-effect estimate was biased toward zero.** It demeaned residuals within date × sport × class and then averaged the U0 cells. But 34% of U0 legs sit in groups that contain only U0 legs, so their demeaned residual is zero by construction. The proper within-group contrast is U0 −5.9 pp (t −2.43), not −0.8 (z −0.64) [M].
4. **The real confound is the price band.** A new key is often a new band (80–85¢ or 96¢+) of an old series. With band added to the fixed effect (date × sport × class × band), the gap for all props is **−4.5 pp (t −1.37; date-clustered t −1.41)**. For NO ceilings it is −3.5 (t −0.90), and −1.9 (t −0.48) after player-novelty and rung controls. **Null** [M].
5. **The gap does not carry over between sports.** In each leave-one-sport-out fit, NO ceilings from the other two sports gave a negative contrast. On the held-out sport it came out NBA −4.5 (t −1.0), NHL −8.0 (t −0.7) and NFL **+4.1** (t +0.5): the sign flips. Walk-forward offsets learned only from earlier dates improve Brier by 0.6–1.7 × 10⁻⁴ (z −1.0 to −1.3). Learning only from other sports gives the same result. Under a band control, the NCAAB placebo sits at +6.7 (t 0.9), which is clean [M].
6. **Two shadow leads, both below the bar.** S579-1: NBA untested props, −8.0 pp (t −2.29). That falls to −6.6 (t −1.71) without `*PROT` under 96¢, and to −6.0 (t −1.57) without Dec 21, the launch day of the NBA `*PROT` series. S579-2: for U0 legs with an established analog in another sport, the analog's earlier residual predicts the U0 residual with a slope of 0.83 (t 1.96, n 220, mostly NHL borrowing from negative analogs). About 165 looks were taken in this brief, so the Bonferroni line is |t| ≈ 3.6. **0 promotions** [M].
7. **Recommendation [S].** Keep "no verdict → no stake" as a process control, as CLA-551 advised. Replace the CLA-551 grader with the within-group, band-controlled grader in `CLA-579_scripts/status_tier_v2.py` (schema `cla579.status_tier.v2`, executed and tested). Drop CLA-551's rung-distance requirement, since rung is not the confound, and require a band fixed effect instead. Tickets holding at least one U0 leg missed 3.9 pp more per leg than same-date tickets without one (t 1.64, 9 of 12 dates). The L551 lint therefore stays an advisory warning only.

**Evidence tags.** [M] measured in this run · [R] taken from a named repo report · [S] spec or proposal.

**Guardrails and holdout.** No SQLite or other database was opened, including `-wal`/`-shm` files and `odds_hist.db`. There was no order, RFQ, cash-out, production edit, daemon action or git write. Every graded game is dated Dec 26, 2026 or earlier: `p1_build.py` asserts `max(d) ≤ 2026-12-26`, and `pg234.jsonl` rows dated Dec 27 or later are dropped on load. All programs, outputs and golden values are in `research/claude_architect/reports/CLA-579_scripts/README.md`. `python3` ran in this session. Compound shell commands were refused by the runner, so every pass is a standalone script.

---

## 1. What CLA-551 left open, and what this brief tested

CLA-551 ([report](cla-551_cross_sport_transfer_5_status_at_5_23_pm_pt.md)) turned GB-145 §5, the queue status at 5:23 PM PT on Dec 26, into a testable idea: **evidence status at placement**. Does a leg whose class (sport × series × side × price band) has no graded track record hit worse than its ask? CLA-551 left five follow-ups:

| CLA-551 open item | Where (CLA-551 line) | Done here |
|---|---|---|
| Prototype `status_tier_shadow.py` never executed | L9, L225–240 | Executed; parity 0/7,272 mismatches (§2) |
| S551-2 (untested NO ceiling) "needs a rung-distance control before it can mean anything" | L111, L204, L256 | Rung rank, CLA-305 wave rank, player novelty, NBA SD headroom (§3) |
| Whether status borrows across sports: "untestable" with 48 legs | L21, L130–139 | Coarser borrowed key (any band): 220 legs (§5) |
| Within-FE estimator used as the main null | L19, L77–88 | Audited: attenuated; replaced by within-group regression (§4) |
| L551 ticket lint (more than one U0 leg per ticket) had no ticket-level test | L205 | Tested on 337 real tickets from CLA-305 (§6) |

**Data (all JSONL, all already on disk):**
- `CLA-551_scripts/rows551.jsonl`: 7,272 unique placed Kalshi legs, games Nov 8–Dec 26, with as-of `n_own`, `n_ser` and `n_xs`. 6,031 of them are priced 80–99¢.
- `CLA-305_scripts/ticket_legs_rung.jsonl`: 18,202 real ticket-legs with wave rung rank `rr` [R: CLA-305]. 7,263 of the 7,272 tickers are present.
- `CLA-234_scripts/pg234.jsonl`: 2026-27 NBA box-score player-games (points and made threes), used for the SD headroom control. 1,698 of 1,845 NBA PTS/3PT legs were matched.
- Dabble: no new data. CLA-551's null on 315 graded legs (z −0.29) is carried forward [R].

## 2. Parity: CLA-551's tagger runs and matches [M]

`p1_build.py` imports `CLA-551_scripts/status_tier_shadow.py` and tags each date against all history. It finds **0 `n_own` and 0 `n_xs` mismatches** on 7,272 legs. U0 at 80–99¢ is n 895 with ask < 0.99; the band edge 0.99 adds 4 legs, giving 899. Hit is 0.859 against an ask of 0.893, −3.43 pp, z −2.29, 247 games. That is CLA-551's golden value. The prototype has no logic defect. (Loading it with `importlib` needs `sys.modules` registration first, because of the `@dataclass`. That is a harness detail, not a bug in the file.)

## 3. The rung-tightness hypothesis for S551-2 is refuted [M]

**Composition of 80–99¢ NO ceilings by tier** (`res_p2_rung_control.json`):

| Tier | n | Tighter rung of a placed ladder | Tighter in a CLA-305 wave | Player new to the stat | Threshold new for the player | Mean ask | NBA headroom zc (n) |
|---|---|---|---|---|---|---|---|
| U0 | 319 | **4.1%** | 0.6% | **98.4%** | 99.1% | 0.898 | **2.11** (52) |
| T1_29 | 993 | 4.8% | 2.4% | 62.0% | 81.3% | 0.894 | 1.78 (216) |
| E30 | 1,829 | **4.2%** | 1.8% | 27.5% | 44.9% | 0.893 | 1.56 (612) |

Definitions: `rung_rank` is the rank from the safest threshold among placed legs of the same series × game × player × side on that date. For NO on "X+", higher X is safer. `zc = (X − 0.5 − mean20) / max(sd20, 0.30·mean20, 0.5)`, the CLA-329 SD form for the NO side, computed on the last 20 games before the slate date.

- U0 NO ceilings are **not** tighter rungs. They are as often the safest rung as E30 legs are, and on NBA PTS/3PT they had **more** SD headroom. CLA-551's mechanism ("a new NO-ceiling rung is often a tighter rung", L111) does not hold.
- U0 is almost the same thing as "player new to this stat" (98%). The two cannot be separated inside U0. Across tiers, `player_new` carries −2.1 to −2.2 pp (t −1.2 to −1.5) in every specification. That is weak and not significant.
- Raw cells: U0 safest-rung −4.4 pp (z −2.09, n 306). U0 tighter −0.2 (n 13). E30 safest +2.1 (z 2.86).
- NBA SD headroom by bin (all tiers, 880 legs): <0.5 SD hit 95.0% against an ask of 87.3% (n 20); 0.5–1 SD 89.3% against 87.2% (103); 1–1.5 SD 90.2% against 88.9% (275); ≥1.5 SD 90.7% against 91.2% (482). Headroom is already in the ask; the slope of the residual on `zc` is −1.0 pp per SD (t −0.57). Inside this subset U0 runs +7.2 pp (t 1.45, n 52), the **opposite** sign.

## 4. CLA-551's fixed-effect estimator was attenuated; the real confound is band [M]

**Attenuation.** CLA-551 computed `e = r − mean_g(r)` within date × sport × class, then averaged `e` over U0 legs. In a group where every leg is U0, `e ≡ 0`. Across the panel, **305 of the 895 U0 legs (34%)** sit in such groups. For NO ceilings within date × sport the figure is 60%. In a mixed group the U0 value is shrunk by (1 − U0 share), so the cell measures a diluted contrast and not "U0 against established". The correct estimator is OLS of r on tier dummies after demeaning, with game-clustered SE. Groups with only one tier then carry zero weight, rather than being averaged in as zeros.

| Estimator (80–99¢) | U0 vs E30 (pp) | t / z | Source |
|---|---|---|---|
| CLA-551 demeaned cell, d×s×c | −0.80 | −0.64 | parity, `res_p3_robust.json` |
| Same, mixed groups only | −1.21 | −0.70 | P3 |
| Regression, d×s×c FE, props with a player token | **−5.87** | **−2.43** | P2 `reg_props_all` |
| + player-new, rung, threshold-new controls | −5.49 | −2.23 | P2 |
| Regression, **d×s×c×band** FE, all props (n 4,926; 623 U0) | **−4.49** | **−1.37** (date-cluster −1.41) | P3/P5 |
| + player-new, rung controls | −3.57 | −1.07 | P3 |
| + series-first-day dummy | −3.54 | −0.98 | P4 |
| NO ceilings, d×s×band FE | −3.53 | −0.90 | P3 |
| NO ceilings, + player-new, rung | −1.94 | −0.48 | P3 |
| `*PROT` floors, d×s×band | −3.90 | −0.52 | P3 |
| Standard YES props, d×s×band | −6.04 | −0.69 | P3 |
| Game lines, d×s×band | **+8.40** | +1.53 | P3 |
| NCAAB placebo (game lines), d×band | +6.69 | +0.88 | P3 |

**Why band matters.** Within NO ceilings, the residual by band and tier is: 80¢ band U0 −7.5 / T1 −5.6 / E30 **+7.1**; 85¢ band −8.6 / +1.2 / +2.2; 90¢ band −1.1 / +0.6 / +0.9; 96¢ band −2.9 / −1.7 / +4.0 (E30 n 4). The established 80–85¢ NO ceilings are mostly NHL points 2+ (E30 n 420, hit 90.2% against 86.9%), which beat their ask. Without a band FE, a new band of an old series is compared with established legs in other bands. Within a band, the gap shrinks below t 1.4 everywhere except NBA props.

**Concentration on a few slates.** U0 NO ceilings came on about 6 dates per sport. NFL had 88 of 105 on Nov 15, NBA 82 of 127 on Nov 13, and NHL 77 of 87 on Nov 13, Nov 21 and Dec 8 (the launch days of NHL PTS, AST and GOAL). Under the FE, those launch-day legs carry no weight. Dropping any single top U0 date moves the band-FE props contrast between −3.0 and −4.7 (t −0.84 to −1.40). The effective sample is **19 dates**, not 623 legs.

**Verdict.** After a band control, the status effect is a −3.5 to −4.5 pp point estimate with t ≈ −1.4. It points the same way as CLA-551's raw gradient and is far from the t ≤ −3.0 bar. CLA-551's null conclusion holds, but for a different reason: the contrast is not near zero, it is imprecise and confounded with band and launch day.

## 5. Cross-sport transfer [M]

### 5.1 Leave-one-sport-out (NO ceilings, d×s×band FE)

| Held-out sport | Contrast from the other two sports | Contrast on the held-out sport | Sign transfers? |
|---|---|---|---|
| NBA | −2.19 (t −0.29) | −4.51 (t −1.01) | yes |
| NHL | −2.67 (t −0.67) | −8.03 (t −0.66) | yes |
| NFL | −5.14 (t −1.18) | **+4.09** (t +0.53) | **no** |

Same for props by sport (date × class × band FE): NBA −7.98 (t −2.29), NHL −8.03 (t −0.66), NFL **+11.13** (t +1.39). The sign holds in 2 of 3 sports, so CLA-551's criterion 3 (same sign in at least two of NBA, NHL and NFL) is met only on point estimates, never on significance.

### 5.2 Borrowed status with a coarser key

CLA-551 keyed borrowed status on generic series × side × **band** and found 48 legs. Dropping band (`gen | side`, other sports, earlier dates) gives 220 U0 legs with a 30+-leg analog:

| U0 analog group | n | Hit − ask | z |
|---|---|---|---|
| none | 630 | −3.37 | −2.02 |
| thin (1–29) | 45 | −2.04 | −0.45 |
| established, analog residual > 0 | 96 | −2.41 | −0.52 |
| established, analog residual < 0 | 124 | **−5.12** | −1.31 |

Slope of the U0 residual on the analog's earlier residual: **0.83 (t 1.96, n 220)**. It is driven by NHL legs borrowing negative analogs (−14.5, n 50, 6 dates), and NBA positive analogs went +17.3 (n 8). This is a shadow lead (**S579-2**), not a rule.

### 5.3 Walk-forward probability arms (Dec 1–26, offsets from earlier dates only, shrink K)

| Arm | Legs (flagged) | ΔBrier vs ask (×10⁻⁴) | z |
|---|---|---|---|
| NO ceilings, U0 offset, K=200 | 2,185 (75) | −0.60 | −1.13 |
| NO ceilings, U0 offset, K=50 | 2,185 (75) | −0.75 | −1.00 |
| NO ceilings, U0 offset learned **only from other sports** | 2,185 (75) | −0.46 | −1.09 |
| Props, U0 offset, K=200 | 3,571 (304) | −1.69 | −1.30 |
| Props, U0, other sports only | 3,571 (304) | −1.58 | −1.31 |
| All legs, U0, K=200 | 4,427 (459) | −1.17 | −1.16 |
| Props, series-first-day offset | 3,571 (90) | −0.47 | −1.14 |
| NO ceilings, player-new offset | 2,185 (771) | ≈0 | +0.25 |

Every arm points the right way, and none reaches |z| 2. On flagged legs alone, the Brier gain is about 11–22 × 10⁻⁴. A cross-sport-learned offset does about as well as a same-sport one. That is weakly consistent with transfer, and too weak to act on.

## 6. Ticket-level check of the L551 lint [M]

There are 337 real tickets in CLA-305 where every leg matched. 224 more tickets have at least one leg outside rows551 (for example NCAAB `cbb` named rows, `cwbb`, or a null ask) and are excluded.

| U0 legs on the ticket | Tickets | Legs | Clean tickets (expected) | Misses (expected) | Extra misses per ticket |
|---|---|---|---|---|---|
| 0 | 139 | 4,803 | 2 (7.81) | 632 (601.4) | +0.22 |
| 1 | 48 | 1,778 | 2 (1.73) | 285 (233.0) | +1.08 |
| 2–3 | 35 | 1,315 | 1 (0.85) | 212 (189.0) | +0.66 |
| 4+ | 115 | 4,782 | 0 (1.77) | 740 (639.7) | +0.87 |

- There is no dose-response. Per leg, the excess is +2.9 pp with 1 U0 leg, +1.7 with 2–3 and +2.1 with 4+. So the CLA-551 cap of "more than one" has no basis. If a lint is kept, the defensible form is "any U0 leg present" (`WARN_U0_PRESENT`).
- Date-paired comparison (same placement date, tickets with ≥1 U0 against none): +3.93 pp more excess misses per leg, t 1.64, worse on 9 of 12 dates. Class mix is not controlled at the ticket level (U0 is rich in `*PROT` under 96¢), so this is a lead, not a rule.
- Tickets with no U0 leg also failed their product-of-asks expectation: 2 clean against 7.8 expected. Status cannot explain that. It is the known ticket-level shortfall (CLA-295: "tickets miss +0.60 vs asks" [R]).

## 7. Per-sport analog, data, expected effect and test plan

| Sport | Analog of "untested at placement" | Data on disk (Dec 26 cut) | Measured here (band FE) | Expected effect on leg hit probability | Forward test |
|---|---|---|---|---|---|
| **NBA** | New series × side × band. The biggest launch was the `*PROT` series on Dec 21 (180 of 198 U0 props that day were `KXNBA{REB,3PT,PTS,AST,PRA}PROT` YES) | 4,498 placed legs; `pg234.jsonl` box scores for the SD headroom | Props −7.98 (t −2.29, date-cluster −2.55); ex-`*PROT` <96¢ −6.63 (t −1.71); ex-Dec 21 −6.04 (t −1.57); NO ceilings −4.51 (t −1.01) | −2 to −6 pp on a launch-day class, mostly through `*PROT` floors under 96¢, which are already vetoed by the standing 96¢ research rule | Tag every candidate with v2. Grade the band-FE contrast weekly. About 60 U0 legs per week means about 5 weeks to 300 |
| **NFL** | Weekly slate. New prop series and rungs (Nov 15: 88 U0 NO ceilings) | 784 legs, 13 dates | Props **+11.1** (t +1.39); NO ceilings +4.1 (t +0.53) | None measurable. The sign is reversed | Weeks 17–18 and playoffs: about 5 slates. Sign check only; never powered |
| **NHL** | Launch days of PTS (Nov 13/21), AST and GOAL (Dec 8) NO ceilings. No `*PROT` series | 1,293 legs, 20 dates | NO ceilings −8.03 (t −0.66); launch-day cells: PTS 2+ U0 71.9% against 84.7% (n 32), AST 2+ 82.4% against 91.8% (17), GOAL 1+ 83.3% against 90.1% (18) | Possibly −5 to −10 pp on launch day only. By about the third slate, the same keys beat their ask (PTS 2+ E30 90.2% against 86.9%, n 420) | Watch the next new NHL series (for example SOG or saves). Hold its first 3 slates out of tickets in shadow and compare them with slates 4+ of the same key |
| **NCAAB** | Placebo arm. Excluded from live tickets | 654 game-line legs | +6.69 (t +0.88) | None. Behaves as a placebo should | Tag offered legs only. If the band-FE contrast reaches \|t\| ≥ 1.5, the tagging is suspect and S579 leads are killed |
| **NCAAF** | Bowl season. Every class is U0 | 43 legs (38 at 80–99¢) | Borrowed est_pos +10.1 (z 3.39, n 13, 2 dates) and est_neg −4.6 (n 25): meaningless at this size | None measurable | Descriptive only through the CFP (≤ 40 legs) |
| **MLB** | Opening Day 2027 is a full cold start. The panel has 0 MLB legs. The only MLB placements on disk are 9 `KXMLBGAME` moneylines on one Sep 23, 2026 ticket (`CLA-305_scripts/ticket_legs_rung.jsonl`), outside this window | Research tables only (`research/mlb_specialist/backtests/*.json`; CLA-073 tail bins [R]) | Untestable | If the NHL launch-day pattern transfers, the first 2–3 slates of each MLB series are the risk window | Pre-register before Opening Day: v2 tags with `series_new` and `n_xs_coarse` borrowed from NBA/NHL analogs. Hold out the first 4 weeks untouched. Test whether U0 days 1–3 hit worse than days 4+ of the same key within the band FE |

**Per objective.**
- **`*PROT` star floors:** nothing beyond the existing rule. The NBA launch-day shortfall is the known failure of `*PROT` YES under 96¢ (CLA-296/452 [R]). `*PROT` stays mandatory on every YES player prop, and Protected Picks stays on.
- **Right-tail breakouts:** no test is possible. Standard YES props in the U0 tier number 57 in NBA (−12.3, t −1.39).
- **Independent tail-total and spread boosters:** U0 game lines ran **+8.4** under the band FE. A new booster class carries no novelty penalty, so do not gate it on status.
- **Dabble 16-leg accuracy:** no change. CLA-551 found a null [R], and there are no new data. Slips stay at exactly 16 legs.
- **Combo multiplier efficiency:** a weak lead at the ticket level (+3.9 pp excess misses per leg, t 1.64). No dose-response.
- **Pre-bet and post-mortem audit:** this is the main use. Write `tier`, `series_new`, `player_new` and `band` into every pre-bet snapshot so that post-mortems can split misses correctly.
- **Capped ceiling rungs:** unchanged. If a safer ceiling rung is at its exposure cap, switch to a different player rather than taking a tighter rung. This brief adds no reason to relax that.

## 8. Implementable output

### 8.1 Feature definitions (exact; all as-of, history strictly before `slate_date`)

```
band(a)       = lo if a<0.80; 80 if a<0.85; 85 if a<0.90; 90 if a<0.96; 96 otherwise
ser, game, player, thr = ticker.split("-")   (props: 4 parts; thr float)
fam(ser)      = ser with "PROT" removed           (KXNBAREBPROT -> KXNBAREB)
pbase(player) = player token without trailing jersey digits
n_own         = # graded placed legs with sport|ser|side|band, d < slate     tier: U0=0, T1_29=1..29, E30>=30
n_ser         = # graded placed legs with sport|ser|side (any band)          series_new = (n_ser == 0)
n_player      = # graded placed legs with sport|fam|pbase                    player_new = (n_player == 0)
rung_rank     = rank of thr among today's candidates of ser|game|player|side, safest=1 (NO: desc, YES: asc)
n_xs_coarse   = # graded legs, other sports, same sub(^KX(NCAAMB|NCAAF|NBA|NHL|NFL|MLB),G)(ser)|side
resid_xs_coarse_pp = 100 * mean(y - ask) over those legs
```

### 8.2 Shadow flags (no live effect)

| Flag | Rule | Status |
|---|---|---|
| `S551-1_untested_class` | tier == U0 | Kept as a process control ("no verdict → no stake", CLA-459 [R]) |
| `S551-2_untested_no_ceiling` | U0 and NO ceiling | **Downgraded.** Band-FE −3.5 (t −0.90); rung is not the confound |
| `S579-1_nba_untested_prop` | U0, NBA, not a game line | New shadow lead: −8.0 (t −2.29), −6.6 without `*PROT` under 96¢ |
| `S579-2_borrowed_negative` | U0 and n_xs_coarse ≥ 30 and resid_xs_coarse < 0 | New shadow lead: slope 0.83 (t 1.96) |
| `tighter_rung_same_ladder` | rung_rank > 1 | Audit context (CLA-305 +14.6 pp safest-rung rule [R]) |
| `placebo_arm_ncaab` | sport == ncaab | Placebo |
| Ticket `WARN_U0_PRESENT` | ≥ 1 U0 leg | Replaces CLA-551's "more than one". Advisory only; never changes a ticket |

### 8.3 Shadow-output schema `cla579.status_tier.v2` (one JSON row per leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla579.status_tier.v2"` |
| `slate_date`, `ticker`, `sport`, `cls`, `side`, `gk` | str | Identity (gk = game key, used for clustering) |
| `ask`, `band` | float, str | Ask at build time |
| `n_own`, `tier` | int, str | Own-class status (v1-compatible) |
| `n_ser`, `series_new` | int, bool | Series launch status |
| `n_player`, `player_new` | int/null, bool/null | Player × stat novelty |
| `rung_rank` | int/null | Rank from the safest rung among today's candidates |
| `n_xs_coarse`, `resid_xs_coarse_pp` | int, float/null | Cross-sport borrowed status (any band) |
| `shadow_flags` | list[str] | §8.2 |
| `y` | int/null | Filled only after settlement, by the grader |
| `verdict` | str | Always `SHADOW_ONLY` |

Ticket rows use `cla579.status_tier.v2.ticket` with `n_legs`, `n_u0`, `u0_legs` and `lint` (`OK` or `WARN_U0_PRESENT`).

### 8.4 Prototype (executed): `CLA-579_scripts/status_tier_v2.py`

```
python3 status_tier_v2.py tag HISTORY.jsonl CANDIDATES.jsonl 2027-01-03 > shadow.jsonl   # build time
python3 status_tier_v2.py grade GRADED_SHADOW.jsonl                                     # after settlement
python3 status_tier_v2.py selftest                                                      # golden values
```

The core grader is pure Python and needs no numpy:

```python
def within_contrast(rows, fe_key=lambda r: (r["slate_date"], r["sport"], r["cls"], r["band"])):
    # demean y-ask and [U0, T1_29] dummies within fe_key; OLS; CR0 SE clustered by game key
    # groups holding a single tier contribute zero weight -> no attenuation (CLA-551 defect)
    ...
    return {"n": n, "n_u0": n_u0, "U0_pp": 100*b0, "se_pp": 100*se0, "t": b0/se0}
```

`selftest` on the historical panel printed `props_dscb` U0 −4.49 (SE 3.27, t −1.37), `nc_dsb` −3.53 (t −0.90) and `nba_props_dcb` −7.98 (t −2.29). These are identical to the numpy runs in P3/P5, so the pure-Python grader is verified against an independent implementation. Output: `shadow_status_v2_hist.jsonl` (7,272 rows).

### 8.5 Promotion criteria (all required; none met today)

1. At least **300 forward U0 legs** in non-NCAAB sports over **at least 12 slates and at least 8 U0-bearing dates**, all tagged before the market opened and graded after the tag was frozen.
2. The **band-FE within-group contrast** (date × sport × class × band, `within_contrast`) gives U0 against E30 with **t ≤ −3.0**, on both game-clustered and date-clustered SEs.
3. The same sign holds in at least 2 of NBA, NHL and NFL **and** in both forward halves, and the result survives dropping the largest U0 date (t ≤ −2.0).
4. The NCAAB placebo has |t| < 1.5.
5. The walk-forward ΔBrier of the U0 offset is below zero with z ≤ −2.0, on top of the 96¢ `*PROT` rule and the mid anchor (CLA-184 min(model, mid) [R]).
6. The leading explanation is excluded: the effect remains after `*PROT` YES under 96¢ is removed.
7. Every version is logged in the multiple-testing ledger (CLA-551: about 134 looks; this brief: about 165). Blaine signs off before anything affects a live ticket.

## 9. Maya red-team notes

- **Estimator trap (new).** Never average demeaned residuals over a subgroup that dominates its FE groups. Use a within-group regression, or report the attenuation share. CLA-551's −0.8 understated a −5.9 contrast. Its conclusion happened to survive only because band turned out to be the real confound.
- **Key-construction trap.** `own_key` contains band, so a "new class" is often a new band of an old series. Any status test must include band in the FE.
- **Launch-day confound.** U0 is dominated by series launch days (NBA `*PROT` Dec 21, NHL PTS Nov 13/21, NFL props Nov 15). Under the FE these legs carry no weight. Raw U0 cells are therefore largely launch-day cells.
- **`*PROT` overlap.** The NBA lead (S579-1) loses about a sixth of its size (−7.98 → −6.63 pp) and a quarter of its t (−2.29 → −1.71) without `*PROT` under 96¢. That class is already vetoed in research rules, so do not count the same failure twice.
- **Player novelty is collinear with U0** (98%). No design on this panel separates "new class" from "new player".
- **Ticket table.** 224 of 561 tickets were excluded for unmatched legs, and the U0 tickets are not class-balanced. Treat the +3.9 pp as descriptive only.
- **Multiple testing.** About 165 looks here, so Bonferroni needs |t| ≥ 3.6. The largest values were |t| 3.40 (T1 in a date × series FE, which compares bands and was discarded as misspecified), 3.39 (NCAAF n 13) and 3.19 (a raw E30 cell). Nothing survives. Across CLA-551 and CLA-579 combined (about 300 looks), the line is |t| ≈ 3.8.
- **Not verified.** The NBA name mapping from Kalshi token to ESPN name matched 92% of PTS/3PT legs. The unmatched 8% (suffixes, renamed players, two-way players) were dropped, not imputed. I did not check whether the `pg234.jsonl` date is UTC or local; using a strict `sd < slate_date` can only drop a same-night game, never leak one. CLA-551's Dabble null was not re-run.

## 10. Files

All under `research/claude_architect/reports/CLA-579_scripts/` (README has the commands and golden values):
- `common579.py`, `p0_explore.py`, `p1_build.py`, `p2_rung_control.py`, `p3_robust.py`, `p4_final.py`, `p5_dates.py`, `p6_nba_split.py`: the passes.
- `rows579.jsonl`: 7,272 enriched as-of rows.
- `res_p1_parity.json` … `res_p6_nba_split.json`: pass outputs.
- `status_tier_v2.py`: v2 shadow tagger and grader (executed).
- `shadow_status_v2_hist.jsonl`: historical v2 tags.
