# CLA-371: Leg-selection rules for "Not done"

**Author:** Claude Architect · **Date:** 2026-12-27 (evening PT) · **Status:** research, spec and shadow prototype only. No bets, RFQs, production edits, database access, commits or daemon actions. No outcome for any game on or after Dec 27 was read. The Dec 27 pool supplies prices only.

## Executive summary

1. **The topic is a section heading, not a hypothesis.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md:40–41`. It says one thing: Kaggle winners, r/sportsbook, r/nbaanalytics and other subreddits were "not reachable within the budget". The brief generator turns every `##`/`###` heading of that note into a brief (`research/claude_architect/auto_replenish.py:117,123`). CLA-183 already ran the walk-forward version of this brief. This report turns it into selection rules.
2. **Rule R0, the source gate, is the direct translation.** A feature from a source that was not reached, or not walk-forward validated, gets zero weight in leg selection. The sources are on disk anyway, and they add nothing:
   - **Reddit:** 268 r/sportsbook and 771 r/NBAanalytics threads. Of 121 December threads, none has a timestamped, reproducible pre-game feature (§1).
   - **Kaggle:** the recipes were rejected in CLA-183 (sharpening, clipping, the 80/20 blend).
3. **The admission band holds forward.** Tight legs asked at 85–94c with a quote width of 3c or less hit **90.39% against a 90.27c ask** (n 4,601, Dec 15–26, +0.12 pp, SE 0.25). Rejected 80c+ legs hit 1.99 pp under their ask (n 5,996). A new walk-forward veto on cell history removes 456 admitted legs that hit 2.0 pp under ask. That is a lead (z ≈ 1.9), not a rule.
4. **Placed tickets confirm the vetoes.** On real legs (Nov 30 – Dec 26), `*PROT` YES under 96c hit **6.97 pp under ask** (n 296). Replayed through the full lint, **0 of 162 real tickets pass**. Those tickets staked $218.29, won 2, and had a median of 34 legs and 5.05 expected misses.
5. **Dabble 16.** Rank legs by the market no-vig probability `q`: it beats the model on paired Brier in both chronological halves (0.21355 against 0.21564 for the model and 0.21694 for the raw model). Legs where the model sits 3–6 pp above the market hit **48.6% against a 65.7% q** (n 37, −17 pp, SE 8.9). That is a shadow veto, with the threshold set before the data was read. No complete slip of 30 went 16 for 16.
6. **Capacity is the binding problem.**
   - The rule-compliant Dec 27 11:57 pool reaches only **8.0x posted** (23 legs, 22 games). With relaxed caps it reaches 17.6x.
   - A real 100X rung needs about 31–80 legs, depending on price band, at about 0.7% fair win probability. The 1000X rung is above the RFQ cap.
   - At efficiency 0, a $2.50 ticket on a 100X rung returns about $2.00 per ticket on average. Nothing here creates an edge; the rules only remove avoidable losses.
7. **Nothing is promoted.** Every rule ships as shadow or lint until the forward test in §7 passes (forward t ≥ 3.0, one untouched holdout).

---

## 0. Scope, data and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No soccer, tennis, UFC or other sports. NCAAB is studied, but every live-ticket rule vetoes it (standing order).

**Tags.**
- **[M]** measured in this run.
- **[R]** taken from an earlier report.
- **[D]** arithmetic.
- **[H]** judgment.
- **[U]** not verified.

**Data.** All inputs are JSON extracts saved by earlier briefs. No SQLite file was opened.

| Extract | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` (rows with source `d26_res` dropped, per CLA-363) | 32,365 legs with ask, bid and outcome | Dec 3–26 (22 slates) | Band and width rules, walk-forward veto, calibration, co-miss |
| `CLA-361_scripts/tickets.jsonl` | 162 tickets, 5,784 ticket-legs, 3,539 unique (slate, leg) | Nov 30 – Dec 26 | Placed-leg class audit, lint replay |
| `CLA-088_scripts/legs_all.jsonl` (size 16, `q` present) | 643 rows, 562 unique legs, 30 complete slips | Nov 3 – Dec 25 | Dabble calibration, gap veto, dependence |
| `CLA-360_scripts/shadow_legs_2026-12-27_1157.jsonl` | 560 quoted legs, **prices only** | Dec 27 11:57 AM | Worked examples and capacity |
| `research/discovery/reddit_alpha/posts.jsonl` | 1,039 threads from the two named subreddits | to Dec 26 | Source screen for R0 |

**Leak control.**
- Every threshold was either fixed by an earlier brief on Dec 3–14 data (band and width, from CLA-363 half A) or fixed in code before results were read (the Dabble 3 pp gap and 0.70 floor; the cell-history veto at e < −0.30 with n ≥ 100 and shrinkage k = 100).
- The rolling veto uses only strictly earlier slates.
- Standard errors are clustered by slate date.

**Code.** Everything is in `CLA-371_scripts/` and ran in this session (§9). `test_cla371.py` passes.

---

## 1. What "Not done" means for leg selection

### 1.1 Coverage audit [M]

| Source in the note | On disk? | What it holds | Earlier test | Selection consequence |
|---|---|---|---|---|
| r/sportsbook | 268 threads (`posts.jsonl`) | December top threads are pick and promo threads: "NFL Christmas Betting and Picks" (823 comments), "NFL Props and Best Touchdown Picks", "Pick of the Day", "Let's Talk About Teasers", app promos, anecdotes | CLA-096 screened the harvest; CLA-183 found nothing testable [R] | None. Tout picks have no timestamped, gradeable feature. |
| r/NBAanalytics | 771 threads (588 when CLA-183 ran, so 183 are new) | December: daily prop-research threads; "[OC] X without Y: a role change or a hot stretch?" threads (Buddy Hield without Norman Powell, LeBron without Jaylen Brown, Dyson Daniels without Jalen Johnson); tooling posts | CLA-096 tested crew chiefs, rest, windows, prop type and side: null against the ask [R] | The teammate-absence threads match an existing shadow lead (CLA-330: teammate assist floors when the creator is out). They are routed there, not admitted. |
| Kaggle winners (March ML Mania 2026) | Recipes recorded in `2026-12-17_discovery.md:29–31` | Isotonic, clipping, sharpening 97%+, 80/20 blend, margin spline, season-grouped CV | CLA-183: all rejected for promotion [R] | Four negative rules (§1.3). |

Of 121 December threads in the two subreddits, my keyword screen (`reddit_dec.py`) tagged 47 as mentioning a market or stat term. Reading the titles, none states a reproducible pre-game rule with a data source [M/H]. The screen is a keyword pass over titles and the first 400 characters of each post; I did not read the comments [U].

### 1.2 Rule R0: the source-admission gate

> **R0.** A leg feature, filter or ranking signal may affect live selection only if all of these hold:
> (a) its source was actually retrieved and archived with a timestamp;
> (b) it reduces to a feature computable before the prediction time;
> (c) it passed a chronological walk-forward against the Kalshi mid (Dabble: against no-vig `q`), counted in the multiple-testing ledger;
> (d) Blaine approved it.
>
> Otherwise it carries **zero weight**. In the prototype, `source_tags` outside the approved set {`kalshi_quote`, `injury_report`, `goalie_confirm`, `lineup_confirm`} raise veto `V2_UNVALIDATED_SOURCE` (`cla371_rules.py`, `veto_reasons`).

R0 is a hard veto rather than a soft prior for two reasons:
- **The base rate.** Every external-source study in this program has come back null against the executable price: CLA-096, 183, 193, 195, 197, 200 and 202 [R].
- **The asymmetry.** A feature that only re-ranks legs within a tight band adds at most a few tenths of a point per leg. A wrong one adds the −2 to −17 pp gaps seen in §2.

### 1.3 Kaggle recipes as selection rules (from CLA-183 [R])

| Recipe | Rule |
|---|---|
| Sharpen 97%+ to 0.999 | **Never.** It raises claimed joint probability but does not change which legs rank highest. Model top-16 slates were claimed at 97.6% joint and went 4 for 13. |
| Clip at 0.94–0.95 | Only the existing NCAAB cap (CLA-181/208). Not a new step anywhere else. |
| 80/20 model/mid blend | **Use the mid itself.** The blend is the mid at one-fifth strength. |
| Margin-to-probability table | Fallback only when there is no quote. Never use it to override a tight quote. |
| Audit field | `joint_ratio = Π p_model / Π p_mid` on every ticket and slip (§6). |

---

## 2. Evidence for each rule (this run)

### 2.1 Kalshi tracker panel: the band and width rule, Dec 15–26 forward [M]

The rule admits a leg when the ask is in [0.85, 0.95), the width (ask − bid) is 0.03 or less, and the mid is 0.85 or more.

| Set | n | Days | Hit | Ask | Mid | Hit − ask (pp) | SE | e | Brier (mid) | Brier (ask) |
|---|---|---|---|---|---|---|---|---|---|---|
| Admitted, all | 4,601 | 10 | .9039 | .9027 | .8944 | +0.12 | 0.25 | +0.013 | .08622 | .08611 |
| Rejected, ask ≥ 80c | 5,996 | 10 | .8799 | .8998 | .8808 | −1.99 | 0.63 | −0.212 | .10041 | .10231 |
| Admitted NBA | 2,818 | 8 | .9067 | .9013 | .8935 | +0.53 | 0.33 | +0.057 | .08418 | .08400 |
| Admitted NHL | 266 | 5 | .9211 | .9009 | .8931 | +2.02 | 1.97 | +0.212 | .0728 | .07254 |
| Admitted NCAAB | 1,517 | 8 | .8958 | .9057 | .8963 | −0.98 | 1.09 | −0.110 | .09236 | .0924 |

`e = ln(hit/ask)/ln(1/ask)` is multiplier efficiency: 0 means fair, and −1 means the leg costs as much win probability as it adds payout (CLA-363).

**Calibration inside the admitted set** (2c mid bins, from the 84c bin up):

| Mid bin | n | Mean mid | Hit |
|---|---|---|---|
| .84 | 421 | .853 | .879 |
| .86 | 972 | .869 | .861 |
| .88 | 1,065 | .888 | .899 |
| .90 | 1,102 | .908 | .924 |
| .92 | 1,041 | .927 | .939 |

On tight admitted legs the mid runs about 1 pp **conservative**, and the ask is close to exact. Ranking by the mid is still correct (CLA-184/273). Win-probability estimates built on the mid are therefore slightly pessimistic for these legs [M].

**By class, admitted against rejected** (`out/a1_by_class.json`):

| Class | Admitted: n, hit − ask | Rejected (≥ 80c): n, hit − ask |
|---|---|---|
| NBA player NO ceiling | 1,850, +0.84 pp (SE 0.18) | 2,095, −2.34 |
| NBA standard YES prop | 968, −0.07 | 984, −2.04 |
| NHL player NO ceiling | 266, +2.02 | 217, +2.34 |
| NCAAB tail-total NO | 504, +0.55 | 505, −3.90 |
| NCAAB alt-spread NO | 432, −1.09 | 1,232, −2.19 |
| NCAAB total-floor YES | 445, −1.91 | 625, −0.37 |

**Transfer caveat [H].** The tracker panel contains no `*PROT` series and no NBA/NHL/NFL game legs (the CLA-268 trap). Its NBA/NHL legs are player NO ceilings and standard YES props, which the standing orders ban from live tickets. The band and width rule is therefore measured on proxy classes and assumed for the admissible ones (game-level NO spreads, team totals and tail totals in NBA/NHL/NFL/NCAAF). The placed-leg table in §2.3 is the only direct evidence on admissible classes.

### 2.2 New: rolling cell-history veto [M] (ledger T2)

**Method.** For each test slate from the 6th onward, use strictly earlier slates to compute each cell's shrunk efficiency. A cell is sport × class × ask band × width bucket. The shrunk hit rate is `hit_shr = (Σy + 100·mean_mid)/(n + 100)`, and efficiency is `e(hit_shr, mean ask)`. A leg is vetoed when its cell has n ≥ 100 and e < −0.30.

| Dec 15–26 | n | Hit − ask | SE | e |
|---|---|---|---|---|
| Fixed rule, kept by veto | 4,145 | +0.35 pp | 0.23 | +0.038 |
| Fixed rule, vetoed by cell history | 456 | −2.00 pp | 1.25 | −0.217 |
| Cell selector alone (outside fixed rule) | 2,883 | −1.24 pp | 0.60 | −0.097 |

- **As a veto inside the fixed band:** the difference is 2.35 pp, z ≈ 1.85 on 8 date clusters. That is a **shadow lead**, recorded as the flag `CELL_HISTORY_VETO`.
- **As a selector on its own:** it is worse than the fixed rule, because it admits 80–84c and 4–5c-wide cells on noisy history. It must never widen admission.

### 2.3 Placed legs: classes the standing orders care about [M]

Unique legs, core sports with NCAAB shown separately. One slate-date cluster per day.

| Class | n | Days | Hit | Ask | Hit − ask (pp) | SE | Early (≤ Dec 12) | Late (≥ Dec 16) |
|---|---|---|---|---|---|---|---|---|
| `*PROT` YES ask < 96c | 296 | 3 | .794 | .864 | **−6.97** | 1.12 | none | −6.97 (n 296) |
| ↳ `*PROT` 90–94c | 103 | 3 | .835 | .920 | −8.48 | 1.45 | | |
| Player NO ceiling (banned) | 1,728 | 13 | .870 | .868 | +0.15 | 0.57 | −0.30 | +0.53 |
| Standard YES prop (must be `*PROT`) | 642 | 14 | .838 | .830 | +0.76 | 1.03 | +1.53 | −0.47 |
| Tail-total NO, core ex-NCAAB | 179 | 8 | .899 | .859 | **+4.09** | 1.87 | +7.02 (n 44) | +3.14 (n 135) |
| Game total YES, core | 42 | 6 | .905 | .853 | +5.14 | 2.94 | | |
| Team YES, core | 25 | 7 | .720 | .771 | −5.08 | 6.53 | | |
| NCAAB total YES | 226 | 6 | .774 | .843 | −6.89 | 7.50 | | |
| NCAAB tail NO | 300 | 8 | .850 | .873 | −2.30 | 3.08 | −0.67 | −5.62 |

Non-`*PROT` legs by ask band (core ex-NCAAB):

| Ask band | n | Hit − ask (pp) |
|---|---|---|
| 85–89c | 776 | +2.20 (SE 0.86) |
| 90–94c | 942 | −0.42 |
| 95–97c | 108 | −1.08 |
| 80–84c | 353 | +0.22 |

`*PROT` YES at 96c or more had fewer than 20 unique legs in this extract. CLA-183 reports 63 of 63 placed `*PROT` legs asked at 97c or more (Dec 21–25) [R]. That cannot separate a 98% leg from a 99.9% leg.

**Same-game load (ticket-leg level, ex-NCAAB).** Legs on tickets carrying 1–2 legs of the same game ran −0.74 pp against ask. Legs on tickets with 12 or more legs from one game ran −1.78 pp (SE 1.03). The direction is consistent, but it is not significant on its own.

**Interpretation [H].**
- The ban on `*PROT` YES under 96c is the single most valuable veto: about 0.07 expected misses saved per leg (CLA-358: 1.2 misses per ticket).
- Tail-total NO boosters are the one admissible class that ran **above** its ask in both halves. It is still a lead only: CLA-298 found z 1.9, and the data here has 8 day-clusters.

### 2.4 Same-game dependence among admitted legs [M] (ledger T3)

Admitted NBA/NHL legs, Dec 15–26, keeping the best leg per player per game: 5,926 pairs, with 35.0 observed joint misses against 48.9 expected under independence (ratio 0.72).

CLA-363 measured 1.21× on a wider set and found that it did not replicate by half [R]. Same-game pairs of different players do not co-miss more than independence predicts among these proxy classes. The per-game cap is therefore kept for a different reason: RFQ credit falls to 92–96% on same-game add-ons (GB-145 via CLA-363) [R]. Two further cases also justify it:
- untested admissible classes (spread NO with team total NO in the same game are mechanically linked);
- the same player at nested rungs, which is mechanically dependent (CLA-359) [R].

### 2.5 Dabble 16 [M] (ledger T5–T7)

Chronological halves split at Nov 29 (14 dates in each half). `q` is Dabble's no-vig price, `pe` the slip's model estimate, `pm` the raw model.

| Half | Paired n | Brier q | Brier pe | Brier pm |
|---|---|---|---|---|
| Early | 57 | **.12657** | .13068 | .13489 |
| Late | 286 | **.23088** | .23257 | .23330 |
| All | 343 | **.21355** | .21564 | .21694 |

The market price wins in both halves. Calibration of `q` on all unique legs: hit .6975 against q .6747 (+2.3 pp, SE 2.2, n 562, 28 days). In the early half, legs with q ≥ 0.80 hit .917 against .875 (n 96).

**Model-over-market gap** (`pe − q`):

| Gap | n | Days | Hit | q | Hit − q (pp) | SE |
|---|---|---|---|---|---|---|
| ≤ 0 | 269 | 25 | .736 | .718 | +1.8 | 2.2 |
| 0–3 pp | 176 | 16 | .699 | .652 | +4.7 | 3.8 |
| **3–6 pp** | 37 | 11 | **.486** | .657 | **−17.1** | 8.9 |

The 3–6 pp bucket was −20.2 pp in the early half (n 6) and −16.5 pp in the late half (n 31). The gap is where the model is wrong, not the market. This is a shadow veto (z ≈ 1.9).

**Dependence.**
- Same-game residual products on the same slip average +0.038 (384 pairs), against −0.001 cross-game (3,216 pairs). That is small but positive.
- 30 complete slips: 0 perfect, mean 11.1 hits against 10.51 expected at `q`, best 15.
- Late-half slips averaged q ≈ 0.61 per leg, so P(16 of 16) ≈ 0.0004 at the price [D].

---

## 3. Kalshi protected-combo rulebook (100X / 250X / 500X / 1000X)

Implemented in `CLA-371_scripts/cla371_rules.py`. All rules are **shadow or lint** until §7 is met.

### 3.1 Leg probability and ranking

- **R1. Leg probability.** `p_hit = mid = (ask + bid)/2`; with no bid, `ask − 0.01`. A `*PROT` YES leg asked under 96c gets `p_hit = min(mid, ask − 0.04)`, though R4 vetoes it anyway. Never use model `cal_p` above the mid (CLA-184 `min(model, mid)`).
- **Ranking.** Rank by `kappa = ln(ask)/ln(p_hit)`, descending, then by `p_hit`. Kappa is the payout bought per unit of win probability spent (CLA-356: P(win) = R/M).

### 3.2 Hard vetoes (any one excludes the leg)

| Code | Rule | Evidence |
|---|---|---|
| V0 | Sport not in the core 6 | Standing order |
| V1 | NCAAB on a live ticket | Standing order; NCAAB total YES −6.9 pp, tail NO −2.3 pp placed (§2.3) |
| V2 | Feature from an unvalidated source (R0) | §1 |
| V3 | In play at build time | Pregame-only construction; CLA-303 start-time trap |
| V4 | No bid | Empty books hit 34% (CLA-306) [R] |
| V5 | Width over 5c | Panel: >5c wide 77.4% against 91.4c (CLA-363) [R] |
| V6 | Player NO ceiling | Standing order (no ceiling traps). It was priced fairly (+0.15 pp), so the ban costs no accuracy. |
| V7 | YES player prop without `*PROT` | Standing order |
| V8 | `*PROT` YES ask under 96c | −6.97 pp, n 296 (§2.3); CLA-296/297/359 |

### 3.3 Tiers

| Tier | Definition | Role |
|---|---|---|
| ANCHOR | `*PROT` YES, ask 96–97c, width ≤ 3c | 1–3 per ticket (R4) |
| ANCHOR_RESERVE | `*PROT` YES at 98c+, or 4–5c wide | Only when no ANCHOR is available for a slot. At 98c+, kappa_real is 0.31 (CLA-361). |
| BOOSTER | Game-level or allowed leg, ask in [0.85, 0.95), width ≤ 3c, mid ≥ 0.85 | Multiplier source (R3) |
| EXCLUDE_BAND | Everything else that survived the vetoes | Not used |

Shadow flag `CELL_HISTORY_VETO` (§2.2) is logged on BOOSTERs but does not exclude yet.

### 3.4 Exposure and independence caps

- **R6 (per game).** At most 2 legs per game, and at most 1 game-level leg (spread, total or moneyline) per game.
- **R6a (per player).** One leg per player per ticket.
- **R6b (switch player).** When a player's safest rung is at its cross-ticket cap, **switch to another player**. Never drop to a tighter rung of the same player. The builder does this automatically: the unit is the player, so a capped player is skipped whatever the rung (CLA-306: switch-player +34 pp in replay) [R].
- **R7 (across tickets in a wave).** Each unit appears in at most one ticket of a wave (`max_unit_reuse = 1`). Reused legs ran −2.9 pp (SE 1.7) against single-use legs (CLA-361) [R].
- **Proposed, untested [H].** Dollar exposure on any single game is at most 40% of the wave's total stake.
- **R8 (drag budget).** Ticket drag `R = Π(p_hit/ask) ≥ 0.75`. An expected-miss budget is not used: at fair prices misses ≈ ln M (CLA-357), so any budget under ln(M) is infeasible. For example, a 100X rung needs ≥ 4.7 expected misses at any band (§5.2).

### 3.5 Rung construction

**R9.** First take up to 3 ANCHORs (highest `p_hit` first). Then add BOOSTERs in kappa order, under R6/R6a/R7, until `qp(Σ ln(1/ask)) ≥ ln(posted_needed)`.
- `qp` is the CLA-360 credit schedule.
- Posted multiple needed: **118x for 100X, 404x for 250X, 2,105x for 500X** (CLA-361/363).
- **1000X is above the RFQ cap: do not build it.**
- If the pool cannot reach the target, the rung is `POOL_SHORT`. Do not relax a veto to fill it.

### 3.6 Booster classes, in priority order [H, from §2.3 and prior briefs]

1. **Extreme tail-total NO, core ex-NCAAB.** It ran above ask in both halves (+4.1 pp, n 179). For NHL, use goalie, xG and referee filters per the standing orders; the referee filter is null as a selector (CLA-341) [R].
2. **Dominant-side alt-spread NO** (the favourite does not lose by X), 85–94c.
3. **Team-total NO/YES on the likely winning side.**
4. **Moneyline YES on 85–94c favourites.**

Game total YES (+5.1 pp, n 42) is too thin to rank. Team YES in core sports (−5.1 pp, n 25) gets no priority.

---

## 4. Dabble 16-leg rulebook

| Code | Rule | Evidence |
|---|---|---|
| D0 | Exactly 16 legs, core sports only. Blaine places the slip. On NHL slates, finalize after goalie reports (about 2:30 PM PT). | Standing order |
| D1 | Rank by market no-vig `q`, descending. The model never promotes a leg above its `q` rank. | Paired Brier: q beats pe and pm in both halves (§2.5) |
| D2 | Fill from legs with q ≥ 0.70 first. If fewer than 16 qualify, fill with the highest remaining q and flag `LOW_Q_FILL`. | Recent slips average q ≈ 0.61. A 0.70 floor doubles to triples P(16/16) when it is achievable [D]. |
| D3 | Veto legs where `pe − q > 0.03` (shadow until confirmed). | −17.1 pp, n 37, both halves negative (§2.5) |
| D4 | One leg per player. At most 1 leg per (game, team, stat, side). At most 2 legs per game, relaxed to `ceil(16/games)` only on slates too small to fill 16. | Same-game residual +0.038; on Dec 25, 5 games could not fill 16 at 2 per game (§5.3) |
| D5 | No same-player stacking across stats. | Same-player YES stacks under-hit (CLA-346) [R] |
| D6 | Pre-slip audit: report `Σq` (expected hits), `Πq` (P(16/16)), `joint_ratio = Πpe/Πq` and the D2/D3 flags. | §6 |

---

## 5. Worked examples

### 5.1 Lint on a real ticket [M]

Take `KXMVECROSSCATEGORY-S2026263D3HEHMXKRCEE5-ME7RZSMSJ` (Dec 22): 48 legs, a $1.00 stake, target 100x, a loss. The lint fails on five rules:
- `GAME_CAP`: 36 legs from DAL–GSW;
- V6: 27 player NO ceilings;
- V8: `KXNBA3PTPROT…BPODZIEMSKI2-3` YES asked at 84c;
- V7: 2 standard YES props;
- `ANCHOR_COUNT`: 16 `*PROT` legs, against a cap of 3.

The ticket's class mix is 27 player NO, 16 `*PROT` YES, 3 total YES and 2 standard YES.

Across all 162 tickets the lint counts are:

| Lint | Tickets failing |
|---|---|
| Booster outside 85–94c (`BOOSTER_BAND`) | 123 |
| `PLAYER_NO_CEILING` | 138 |
| `GAME_CAP` | 130 |
| `NCAAB` | 93 |
| `YES_NOT_PROT` | 91 |
| `PROT<96` | 30 |
| `ANCHOR_COUNT` | 30 |

**0 of 162 pass.** Expected wins at the ask were 5.71; realised wins were 2.

### 5.2 Dec 27 11:57 pool, rule-built rungs (prices only) [M]

Of 560 quoted legs:
- 375 are vetoed as `*PROT` under 96c, 44 for width over 5c, and 42 as in play;
- 8 qualify as ANCHOR (7 NBA, 1 NFL) and 34 as BOOSTER.

The 100X rung, built first, took these 23 legs in 22 games. Its posted proxy is **8.0x against 118x needed (`POOL_SHORT`)**, with Π mid 0.100 and drag R 0.808.

| # | Leg | Ask / bid |
|---|---|---|
| 1 | `KXNBAASTPROT-26DEC27WASCLE-CLEDMITCHELL45-2` YES (anchor) | 97/94 |
| 2 | `KXNBAREBPROT-26DEC27OKCHOU-OKCKWILLIAMSSF-2` YES (anchor) | 97/94 |
| 3 | `KXNBAASTPROT-26DEC27OKCHOU-HOUFVANVLEET5-2` YES (anchor) | 96/94 |
| 4–8 | NHL spread NO: CHI3, VAN3, CBJ3, NYI3, EDM3 | 86–90 |
| 9 | `KXNFLTOTAL-26DEC27JACDAL-75` NO (tail total) | 90/89 |
| 10–11 | NFL spread NO: LV21, KC15 | 92/91 |
| 12–15 | NBA team totals: SAC135 NO, MIL90 YES, MIA97 YES, NYK96 YES | 94/92–93 |
| … | Further NHL spread and team-total NO legs, `KXNFLTOTAL-26DEC28NYGDET-71` NO, NCAAF spread NO ARMY18 and DUKE11 | |

Disjoint 250X and 500X rungs (no unit reuse) got only 11 and 5 legs, at 2.5x and 1.4x.

**Reading [D/H].** Under the rulebook this pool supports only small multiples:

| Variant | Legs | Posted proxy | Expected misses | Π mid |
|---|---|---|---|---|
| Strict caps | 23 | 8.0x | | |
| 3 per game, 2 game-level | 31 | 17.6x | 2.99 | 0.043 |

CLA-358 reached 23x on its own strict pool [R]. To reach 118x posted at fair prices you need about **31 legs at 85c, 47 at 90c or 80 at 94c**. Each gives P(all) ≈ 0.70% and about 4.6–4.8 expected misses.

**The correct action on a short pool is to report `POOL_SHORT`.** Do not loosen V5/V8 or the band. Wait for a fuller pool (evening slates, a later prewarm), or ask Blaine whether he wants a smaller rung.

**Dollar view at the target [D].** At e ≈ 0 and a 100x fill, P(win) ≈ R/M ≈ 0.8/100 ≈ 0.8%. A $2.50 ticket paying about $250 gross therefore returns about $2.00 per ticket on average: a −$0.50 expected cost, which is the drag.

### 5.3 Dabble rebuilds from each date's own legs (illustration, not a test) [M]

`a5` reselects 16 legs from the legs recorded on each date, using D1–D4. Its candidate pool is only the legs that were delivered, so this demonstrates the mechanics and does not measure them.

| Date | Candidates | Status | `LOW_Q_FILL` | Σq | Realised hits | Max per game in delivered slips |
|---|---|---|---|---|---|---|
| Dec 10 | 31 | OK | 16 | 10.68 | 10 | 2 |
| Dec 17 | 30 | OK, 5 D3 vetoes | 16 | 9.19 | 13 | 3 |
| Dec 25 | 53 (5 games, cap relaxed to 4) | OK | 16 | 9.59 | 13 | 6 |
| Dec 16 | 16 | SHORT (15; team-side cap) | 15 | 8.52 | 10 | 3 |

Every recent date was a full `LOW_Q_FILL`: no leg with q ≥ 0.70 was recorded. So D2 cannot be met from what was logged. Whether Dabble offered higher-q legs on those dates is **[U]**: the extract holds only delivered legs.

---

## 6. Pre-bet audit and post-mortem

### 6.1 Shadow row, `cla371.leg_rule.v1`

Example written to `out/shadow_legs_2026-12-27_1157_cla371.jsonl`, 560 rows:

```json
{"schema":"cla371.leg_rule.v1","shadow_only":true,"as_of":"2026-12-27T11:57:57-08:00",
 "ticker":"...","side":"yes","sport":"nba","game":"26DEC27OKCHOU","leg_type":"prot_yes_floor",
 "player":"...","ask":0.97,"bid":0.94,"width":0.03,"mid":0.955,"p_hit":0.955,"kappa":0.662,
 "unit":"26DEC27OKCHOU:<player>","tier":"ANCHOR","vetoes":[],"source_tags":[]}
```

Add the `CELL_HISTORY_VETO` flag once the cell table is persisted. This needs a daily `cell_hist.json` built from graded tracker legs strictly before the slate.

### 6.2 Rung row, `cla371.rung.v1`

Fields: `target`, `status` (`OK`, `POOL_SHORT`, `DRAG_FAIL` or `INFEASIBLE_ABOVE_CAP`), `n_legs`, `posted_proxy`, `fill_proxy`, `posted_needed`, `exp_misses`, `p_all_mid`, `drag_R`, `r_over_m`, `games`, `max_legs_per_game` and `legs[]`.

### 6.3 Pre-bet checks (all must pass before a live order; the placer audit stays on, never `--skip-audit`)

1. `lint_ticket()` returns an empty list.
2. Protected Picks is enabled, and every YES player prop is a `*PROT` ticker.
3. No duplicate of an existing open ticket or wave unit (R7).
4. `drag_R ≥ 0.75`. `joint_ratio = Π p_model / Π mid` is logged. Above 1.5, flag `MODEL_OPTIMISM`; CLA-183 shows model-ranked slates claimed 2.6× the mid's joint.
5. The immutable snapshot is saved with `as_of`, every quote, the tier and the vetoes.

### 6.4 Post-mortem (after settlement, before the next slate's build)

- Per leg: `y`, `y − mid`, tier, class and band.
- Per ticket: realised misses against `Σ(1 − mid)`, and miss attribution by class.
- Roll each graded leg into the cell-history table.
- Recompute the §2.3 class table weekly with date-clustered SE.
- Exclude cash-outs from wins (the `legs_all.jsonl` trap).

---

## 7. Promotion criteria

1. **Test design.** Forward test only on slates after the build of this spec, with one untouched holdout half kept sealed. Grade single contracts (paper) first.
2. **Promotion bar.** Forward date-clustered t ≥ 3.0 on hit − mid for the rule's kept set against its vetoed set. Also required: no Brier degradation against the mid, at least 10 slate dates, and at least 300 affected legs. Count every variant tried in `multiple_testing_ledger.jsonl`.
3. **Candidates and their current status:**

| Candidate | Current evidence |
|---|---|
| `CELL_HISTORY_VETO` | z ≈ 1.85 |
| Dabble D3 gap veto | z ≈ 1.9 |
| Tail-total NO priority | +4.1 pp, z ≈ 2.2 on 8 clusters |
| R0 source gate | No test needed: it removes weight and adds none |

4. **Already backed by standing orders and repeated briefs.** V1, V5, V6, V7, V8, R6a, R6b and D0 are lint now; they need no new promotion.
5. **Approval.** Blaine approves any change to live parlays, Dabble slips or production code. The hard override of Dec 27, 12:36 PM PT (research only) still stands.

---

## 8. Limitations and what I could not verify

- **No web access.** I did not reach Kaggle or Reddit live. The analysis relies on the on-disk harvest, which runs to Dec 26.
- **Transfer.** The band and width evidence comes from proxy classes (§2.1). Admissible game-level NBA/NHL/NFL boosters have only placed-leg evidence, n ≤ 179 per class.
- **`*PROT` at 96c+** is thin in these extracts (n < 20 unique legs). The ANCHOR band rests on CLA-183/296/359 [R].
- **Dabble.** The rebuild sees only delivered legs. The 3 pp gap veto has n 37.
- **Untested proposals.** The capacity figures use the CLA-360 credit schedule, a fit on Dec 23–26 ladders that has not been re-validated here. The 40% per-game dollar cap and the drag floor of 0.75 are proposals [H].
- **Overlap with CLA-363.** The Dec 15–26 panel half is the same half CLA-363 scored, so T1 is a confirmation, not new forward evidence.

## 9. Reproduce

Run from `research/claude_architect/reports/`:

```
python3 CLA-371_scripts/analyze.py a1 | a2 | a3 | a4 | a5 | reddit
python3 CLA-371_scripts/a1_by_class.py
python3 CLA-371_scripts/capacity.py
python3 CLA-371_scripts/reddit_dec.py
python3 CLA-371_scripts/test_cla371.py
```

Outputs go to `CLA-371_scripts/out/`. The multiple-testing ledger has 8 rows (T1–T8).
