# CLA-184 — Walk-Forward Validation: "Current gaps (from MASTER_FINDINGS.md and queue.json)"

Worker 3, 2026-12-27. Research only: no orders, no RFQs, no database opened, no production file edited, nothing committed.

**What the topic is.** The brief's topic is the heading "Current gaps (from MASTER_FINDINGS.md and queue.json)" in `research/discovery/2026-12-24_discovery.md`. That section makes four claims, all written from Dec 1–16 data:

| # | Claim in the discovery note | Where it came from |
|---|---|---|
| G1 | Every completed study is no-edge at executable prices; Dec 1–16 real-ask legs are negative after fees (NBA all-Kalshi −1.27 pp, NCAAB −2.15% ROI) | `research/freebuff_runs/MASTER_FINDINGS.md` lines 31, 158, 220 |
| G2 | Calibration of 90%+ legs in parlay math is the one repeated deployable fix: NCAAB raw p overstates a joint chance about 3.5x; use the ask or 0.94–0.95 | line 69 |
| G3 | RFQ fill-to-fair falls with leg count and same-game concentration (median 0.514 for 3-sport tickets against 0.860 for 1-sport) | lines 54, 242 (FBQ-016) |
| G4 | Recent wins are conditional only (NBA NO "miss0" +5.90 pp, not confirmed in the broad sample) | lines 31, 318–322 (FBQ-024) |

This report tests each claim on dates after the ones it was written from (Dec 17–26), and asks the brief's question of each: does acting on it raise the realized hit rate or improve the calibration of 90%+ legs, protected floors, NO ceilings and tail-total boosters?

---

## 0. Bottom line

**Overall verdict: PROMOTE one rule (price-anchored probability for parlay math and for the 90% floor). REJECT three things (the flat 0.94–0.95 substitute, sport-count and same-game terms as pricing rules, the zero-prior-miss slice as an edge). Four items go to shadow.**

| Claim | Forward result (Dec 17–26) | Verdict |
|---|---|---|
| G1 no edge at the ask | **Holds.** Tracked legs asked 90c+ hit 0.5 pp under the ask in NBA (1,441 legs, SE 1.1) and 1.5 pp under in NCAAB (1,463 legs, SE 0.9); fee-adjusted return −1.0% and −2.0%. Dec 26 NBA: −0.4 pp (318 legs). The one exception is NHL points NO: +4.3 pp on 149 legs over 4 dates, after −0.9 pp on 466 legs before. | Confirmed. NHL NO is shadow only |
| G2 "raw p overstates the joint chance" | **Holds and is larger.** NCAAB legs the model rates 90%+ hit 91.2% against 94.8% claimed (+3.6 pp, SE 1.0). Over 60 legs that is a 10x overstatement (5.8x before Dec 17). | Confirmed |
| G2 "use the ask" | **Half right.** The ask cuts the gap to +1.4 pp (2.1x over 60 legs). `min(model, ask)` cuts it to +0.3 pp (1.0x); the mid gives +0.5 pp (1.15x). | Promote `min(model, mid)` |
| G2 "or a conservative 0.94–0.95" | **Fails.** A flat 0.945 on the same legs overstates by 3.3 pp (8.5x over 60 legs), no better than the raw model. 22% of the model's 90%+ legs are priced under 90c and hit 82.5%. | Reject |
| G3 fill-to-fair by sport count | Raw ordering **replicates** (median fill kept 0.80 / 0.59 / 0.47 of the posted multiple for 1 / 2 / 3+ sports; 99 fills). After controlling for posted multiple the 3-sport term is −0.10 log units with SE 0.26 on two days. The sport term improves forward prediction error by 1.3%. | Reject as a pricing rule; posted multiple is the driver |
| G3 same-game concentration | **Does not replicate.** Tickets with 7+ legs from one game filled 20% below the control before Dec 17 and 1% below after. Adding the term made forward error worse (0.555 against 0.537). | Reject |
| G4 NBA NO zero-prior-miss | The +5.90 pp does not carry: tracked legs +2.0 pp (SE 1.2, 438 legs) on Dec 17–25, −1.1 pp (77 legs) on Dec 26, +0.1 pp pooled over Dec 3–26. | Confirmed as "conditional only"; reject as an edge |

Hit rate and calibration by the segments the brief names (forward window only):

| Segment (ask 90c+ unless noted) | Legs | Dates | Mean ask | Hit | Hit − ask (SE) | Does any of the four claims improve it? |
|---|---|---|---|---|---|---|
| 90%+ legs by model, NCAAB lines (tracked) | 1,305 | 6 | 92.6 | 91.2 | −1.4 (1.0) | **Yes.** Requiring ask 90c+ as well lifts the set to 93.7% (1,014 legs); the 291 dropped legs hit 82.5% |
| 90%+ legs, NBA props (tracked) | 1,441 | 6 | 93.5 | 93.0 | −0.5 (1.1) | No. The NBA calibrated probability is already tied to the price (+0.04 pp against it) |
| Protected floors (`*PROT` YES, placed) | 379 | 5 | 93.5 | 88.9 | −4.6 (1.1) | Not by G1–G4. Split by ask: 96c+ hit 91 of 91; 90–95c hit 85.4% against 92.3c (shadow flag F3) |
| NO ceilings (placed, all sports) | 617 | 7 | 93.4 | 93.2 | −0.2 (1.1) | Weakly. Zero-reach NO ceilings ran 1.6 pp better against their ask than the rest (SE 0.95, 18 dates) but reversed on Dec 26 (shadow flag F1) |
| Tail totals and spreads, NO side (placed) | 64 | 6 | 91.8 | 92.2 | +0.4 (2.4) | No measurable effect; sample too small |
| Tail totals, YES side (placed) | 27 | 5 | 92.0 | 88.9 | −3.1 (5.4) | No; −6.1 pp (97 legs) in Dec 1–16 as well |
| NCAAB totals (tracked) | 620 | 6 | 93.2 | 91.1 | −2.1 (1.5) | Only through the floor rule above |
| Dabble 16-leg slips | 386 legs with model and Dabble price | 24 | — | 67.4 | — | The Dabble no-vig price out-scores the raw model (Brier 0.2128 against 0.2159); no overstatement to correct after Nov 14 |

At ticket level the cost of ignoring G1 and G2 is visible in dollars: 131 fully priced tickets placed for Dec 17–26 ($297 staked) carried 5.14 expected misses each at their asks and realized 6.21; independence at the asks implied 2.7 all-hit tickets and none came in; 6 of 131 finished with at most one miss.

**What to build (§8).** One rule for the parlay math (`p_joint = min(model, mid)`, never a constant; a leg counts as 90%+ only when its ask is 90c+ too), one audit line in the post-mortem (expected misses at `p_joint` against realized), and a shadow log for four flags with fixed promotion tests. None of this touches Protected Picks, `*PROT` on YES props, the 16-leg Dabble format or stake sizing.

---

## 1. Scope, data, method, limits

### 1.1 Scope

- Six core sports only. The tracked panel covers NBA props, NCAAB game lines and NHL points; NFL, NCAAF and MLB appear only through placed legs (NFL 89 legs at 90c+ in the forward window, NCAAF 2, MLB 0). Where a sport has no data the table says so; nothing is extrapolated to it.
- Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. The `*PROT` shortfall found below is handled as a probability haircut and a selection preference among protected legs, not as a reason to drop protection.
- Dabble slips are exactly 16 legs throughout.

### 1.2 Data

| Panel | Rows | Dates | Source file |
|---|---|---|---|
| Tracked legs, last pregame quote (ask, mid, production calibrated probability, result) | 25,712 (NBA 11,914; NCAAB 11,919; NHL 1,879) | Dec 3–25 | `CLA-103_scripts/panel_trk.jsonl` (built from `research/forward_tracker/log.jsonl` + `results.jsonl`) |
| Dec 26 holdout, box-score graded | 1,265 (NBA 972; NHL 293) | Dec 26 | `CLA-173_scripts/dec26.jsonl` (from `research/model_continuous/round_549/legs_dec26.csv`) |
| Placed ticket legs, graded through Dec 26 | 18,202 ticket-leg rows; 8,066 unique priced core-sport legs | Sep 23 – Dec 26 | `CLA-175_scripts/tl.jsonl` (from `data/real_kalshi_combos.jsonl`) |
| Fully priced, fully graded tickets | 413 | 42 days | same file, grouped by ticket |
| Placed legs with a model probability | 728 at model 90%+ in December | Dec 1–25 | `CLA-103_scripts/panel_plc.jsonl` |
| Combo fills, every leg ask known, pregame, core sports | 234 (135 to Dec 16; 99 after) | Oct 21 – Dec 26 | `CLA-079_scripts/obs.jsonl` |
| NBA legs with last-20-game history | 13,215 tracked legs; 7,606 box rows | Dec 3–25; boxes Oct 20 – Dec 25 | `CLA-053_scripts/nba_panel_box.jsonl`, `box_rows.jsonl` |
| Dabble graded unique legs | 962 | Oct 21 – Dec 11 | `CLA-111_scripts/wf_legs.jsonl` |

Every quote in the tracked panel is 5c wide or tighter, so the wide-quote trap (asks on 8c+ quotes overstate hit rates) does not enter.

### 1.3 Method

- **Chronological split.** The claims were written from Dec 1–16 data, so Dec 3–16 is the training window (the tracker starts Dec 3) and Dec 17–25 is the test window: 6 NBA slates, 6 NCAAB slates, 3 NHL slates. Dec 26 is a second, later holdout for NBA and NHL. Placed-leg tables use Dec 1–16 against Dec 17–26.
- **Fixed-number rules need no fit.** "Use the ask", "use 0.945", `min(model, ask)` and the zero-prior-miss flag are scored on every test date as written. Anything fitted (the expanding flat value, the level shift, the posted-multiple control, the sport-count and same-game adjustments) is fit on strictly earlier dates only.
- **Information timing.** Asks, bids and model probabilities are the last pregame values. The last-20-game history uses games that tipped before noon UTC of the slate date. Outcomes are used only for scoring.
- **Errors.** Standard errors are clustered by date (by game for the single-date Dec 26 holdout). With six test dates a 95% interval is about ±2.6 standard errors, not ±2.
- **Joint overstatement.** `J_k = (geometric mean of the claimed probability / realized hit rate)^k`. J60 reproduces the "60-leg joint chance" wording of the claim; J16 is the same quantity for a 16-leg slip.
- **Fee.** Return figures subtract `0.07 × ask × (1 − ask)` per contract, unrounded. Kalshi rounds the fee up per order, so small orders do slightly worse than shown.
- **Tools.** The runner refuses Python and DuckDB. Every number was computed with single-line `jq` programs, saved in `CLA-184_scripts/README.md`. The Python prototype in that folder was written but **not executed**.

### 1.4 Limits

1. **The forward window is short.** Six or seven dates per sport. A result at 2 standard errors here would be expected by chance about once in ten tests, and this report runs more than ten.
2. **"Fill-to-fair" is not the same quantity as in FBQ-016.** That study divided the fill by a model fair value. I use the fill against the product of leg asks (the posted multiple), because the leg asks are on disk for every ticket and model probabilities are not. Levels differ (my Dec 1–16 medians are 0.96 / 0.72 / 0.57 against the note's 0.860 / 0.514 for 1 and 3 sports); the ordering is what is tested.
3. **The zero-prior-miss flag is rebuilt, not copied.** FBQ-024 used season-to-date history; I use the last 20 played games: the stored last-20 maximum for Dec 3–25, and my own rebuild from box scores for Dec 26 (the rebuild matches the stored maximum on 13,205 of 13,215 earlier legs; 591 of 665 Dec 26 legs could be mapped to a player). With that flag and the full ticket ledger the Dec 3–16 placed slice is 151 legs at −2.1 pp (SE 2.0), not 105 legs at +5.90. I could not rebuild the study's exact 105 legs, so the Dec 1–16 number is quoted from the note and the forward numbers are mine.
4. **Placed legs are a selected sample.** Builders chose them. Calibration fit on placed legs has moved the wrong way out of sample before; the promoted rule is therefore judged on the tracked candidate universe, and placed legs are used for description.
5. **Leg outcomes, not payouts.** Ticket "wins" below mean every leg hit. Payouts under the one-miss collection are not recorded in any readable file.
6. Sibling briefs CLA-181 (gap context) and CLA-185 to CLA-187 were running or queued while this was written; their numbers were not available to cross-check.

---

## 2. G1 — "No edge at executable prices"

### 2.1 Tracked legs: training against test

| Sport, band | Window | Legs | Dates | Ask | Hit | Hit − ask (SE) | Hit − mid | Return after fee |
|---|---|---|---|---|---|---|---|---|
| NBA, all | Dec 3–16 | 7,320 | 11 | 83.60 | 83.06 | −0.54 (0.53) | +0.26 | −1.71% |
| NBA, all | Dec 17–25 | 4,594 | 6 | 83.57 | 83.22 | −0.35 (0.55) | +0.59 | −1.48% |
| NBA, all | Dec 26 | 972 | 1 (8 games) | 83.85 | 83.85 | 0.00 (1.60) | +1.02 | −1.05% |
| NBA, 90c+ | Dec 3–16 | 2,190 | 11 | 93.36 | 92.24 | −1.12 (0.34) | −0.24 | −1.65% |
| NBA, 90c+ | Dec 17–25 | 1,441 | 6 | 93.51 | 92.99 | −0.52 (1.10) | +0.48 | −1.00% |
| NBA, 90c+ | Dec 26 | 318 | 1 | 93.45 | 93.08 | −0.36 (1.55) | +0.72 | −0.84% |
| NCAAB, all | Dec 3–16 | 8,693 | 13 | 84.55 | 83.67 | −0.89 (0.38) | +0.21 | −1.97% |
| NCAAB, all | Dec 17–23 | 3,226 | 6 | 83.93 | 83.82 | −0.11 (1.15) | +0.77 | −1.09% |
| NCAAB, 90c+ | Dec 3–16 | 3,957 | 13 | 94.83 | 93.86 | −0.98 (0.45) | +0.34 | −1.38% |
| NCAAB, 90c+ | Dec 17–23 | 1,463 | 6 | 94.83 | 93.30 | −1.53 (0.87) | −0.59 | −1.96% |
| NHL points, all | Dec 3–16 | 1,637 | 11 | 82.81 | 82.16 | −0.65 (0.96) | +0.18 | −1.89% |
| NHL points, all | Dec 17–21 | 242 | 3 | 82.22 | 87.19 | +4.97 (3.05) | +5.70 | +4.80% |
| NHL points NO, 90c+ | Dec 3–16 | 466 | 11 | 92.32 | 91.42 | −0.90 (1.14) | +0.01 | −1.50% |
| NHL points NO, 90c+ | Dec 17–21 | 50 | 3 | 93.10 | 98.00 | +4.90 (2.71) | +5.77 | +4.76% |
| NHL points NO, 90c+ | Dec 26 | 99 | 1 (11 games) | 93.04 | 96.97 | +3.93 (1.63) | +4.87 | +3.72% |

Reading:

- **NBA and NCAAB: the claim holds forward.** Return after fees is negative in every NBA and NCAAB row. At 90c+ the shortfall against the ask is 0.4–1.5 pp, the same size as the half-spread, and legs are calibrated to the mid within 0.6 pp in every row.
- By side at 90c+ in NBA: NO legs −1.12 (SE 0.47) then −0.04 (1.24) then +0.85 on Dec 26; YES legs −1.13 (0.95) then −1.80 (0.92) then −1.69 on Dec 26. The YES side is the consistently weak one.
- By NCAAB family at 90c+: spreads −0.63 (0.54) then −1.12 (0.81); totals −1.38 (0.56) then −2.11 (1.51); moneylines −0.27 then −0.95 (126 legs in all).
- Dates with a negative gap at 90c+: NBA 9 of 11 then 2 of 6 (the two negative test slates, Dec 21 and 23, were two of the three largest); NCAAB 11 of 13 then 4 of 6; NHL 6 of 11 then 1 of 3.
- **NHL points NO is the exception:** 145 of 149 hit after Dec 16 (97.3% against a 93.1c ask). Pooled over Dec 3–26 it is 92.9% against 92.5c on 615 legs, which is nothing. Two earlier briefs flagged the same cell at about +2 pp. It stays a shadow watch (flag F2): four dates do not overturn eleven.

### 2.2 Can the gap be turned into a correction?

If legs run about 1 pp under the ask, the natural fix is to subtract the gap measured on earlier dates. Walk-forward, on legs asked 90c+ (first five dates per sport are training only):

| Sport | Window | Legs | Brier at ask | Brier at mid | Brier at ask + prior gap |
|---|---|---|---|---|---|
| NBA | Dec 8–16 | 1,527 | 0.07369 | 0.07359 | 0.07354 |
| NBA | Dec 17–25 | 1,441 | 0.06500 | **0.06487** | 0.06504 |
| NCAAB | Dec 8–16 | 2,387 | 0.05254 | **0.05243** | 0.05256 |
| NCAAB | Dec 17–23 | 1,463 | 0.06161 | **0.06138** | 0.06142 |
| NHL | Dec 17–21 | 50 | **0.02163** | 0.02224 | 0.02259 |

The learned shift beats the raw ask once in the two large test cells and never beats the mid there. The mid needs no fit and is the better number. That agrees with CLA-103 and CLA-173.

### 2.3 Placed legs, 90c+, by class

| Class | Window | Unique legs | Dates | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| NO ceilings | to Nov 30 | 481 | 11 | 93.45 | 94.18 | +0.73 (1.24) |
| NO ceilings | Dec 1–16 | 557 | 7 | 92.31 | 92.82 | +0.51 (1.07) |
| NO ceilings | Dec 17–26 | 617 | 7 | 93.41 | 93.19 | −0.22 (1.11) |
| Protected floors (`*PROT` YES) | Dec 17–26 | 379 | 5 | 93.53 | 88.92 | −4.61 (1.08) |
| Unprotected YES props | Dec 1–16 | 189 | 8 | 91.80 | 89.42 | −2.39 (2.53) |
| Unprotected YES props | Dec 17–26 | 122 | 6 | 92.29 | 91.80 | −0.48 (1.49) |
| Tail totals, spreads, team totals | Dec 1–16 | 244 | 7 | 92.66 | 91.39 | −1.26 (0.60) |
| Tail totals, spreads, team totals | Dec 17–26 | 91 | 6 | 91.86 | 91.21 | −0.65 (2.92) |

By sport, placed 90c+: NBA +0.09 (SE 0.52, 630 legs) in Dec 1–16, then **−2.40 (0.28, 948 legs)** in Dec 17–26; NHL −0.62 (149) then +2.70 (2.47, 145); NFL −0.64 (1.70, 89 legs, Dec 17–26 only); NCAAB −1.49 (0.78, 227) then −5.68 (28 legs, one date). NCAAF and MLB: no usable sample.

The master findings recorded "real tickets +0.41 pp against the ask" for NBA in Dec 1–16. The forward value is −2.4 pp, and it is the protected floors that moved it (§6.1). The small positive gap on NO ceilings before Dec 17 did not persist either (−0.2).

**G1 verdict: confirmed.** No segment of placed or tracked legs beat its ask after fees in the forward window except NHL points NO on four dates. For parlay math this means the ask is an upper bound on a 90c+ leg's chance, about one half-spread too high.

---

## 3. G2 — "Calibration of 90%+ legs in parlay math is the deployable fix"

### 3.1 NCAAB legs the model rates 90%+ (tracked game lines)

Six candidate numbers to carry into parlay math, scored on the same legs. "Flat 0.945" replaces the model's number with 0.945 on every such leg, which is the claim's second option. "Expanding flat" replaces it with the hit rate of all earlier such legs.

| Probability used | Dec 3–16: mean | claimed − hit (SE) | Brier | J16 | J60 | Dec 17–23: mean | claimed − hit (SE) | Brier | ΔBrier vs mid (SE) | J16 | J60 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Raw model | 94.50 | +2.78 (0.47) | 0.07623 | 1.60 | 5.81 | 94.82 | **+3.63 (1.02)** | 0.08048 | +0.00439 (0.00142) | 1.85 | **10.10** |
| Ask | 93.23 | +1.51 (0.52) | 0.07066 | 1.25 | 2.28 | 92.61 | +1.42 (0.97) | 0.07628 | +0.00019 (0.00023) | 1.22 | 2.09 |
| Mid | 91.98 | +0.26 (0.51) | 0.07049 | 1.00 | 1.02 | 91.70 | +0.51 (0.92) | **0.07609** | 0 | 1.04 | 1.15 |
| Flat 0.945 | 94.50 | +2.78 (0.52) | 0.07672 | 1.61 | 6.00 | 94.50 | **+3.31 (1.05)** | 0.08145 | +0.00536 (0.00153) | 1.77 | **8.51** |
| min(model, 0.945) | 93.05 | +1.34 (0.50) | 0.07565 | 1.26 | 2.36 | 93.19 | +2.00 (1.03) | 0.07999 | +0.00389 (0.00129) | 1.41 | 3.65 |
| **min(model, ask)** | 91.86 | +0.14 (0.51) | 0.07100 | 0.99 | 0.96 | 91.46 | **+0.27 (0.96)** | 0.07622 | +0.00013 (0.00019) | 1.00 | **1.01** |
| min(model, mid) | 91.16 | −0.56 (0.51) | 0.07089 | 0.87 | 0.60 | 90.91 | −0.28 (0.93) | 0.07619 | +0.00010 (0.00013) | 0.91 | 0.70 |
| Expanding flat | 91.71 | +0.08 (0.64) | 0.07676 | 1.01 | 1.06 | 91.41 | +0.23 (1.11) | 0.08041 | +0.00432 (0.00120) | 1.04 | 1.16 |

Legs: 3,333 on 13 dates (hit 91.72%), then 1,305 on 6 dates (hit 91.19%). The expanding flat row covers 2,054 training-window legs (it needs five earlier dates).

What this says:

1. **The overstatement is real and grew.** The "about 3.5x over 60 legs" in the note becomes 5.8x on Dec 3–16 tracked legs and 10.1x on Dec 17–23. The raw model's Brier score is worse than the mid's by 0.0044 (SE 0.0014), three standard errors, in the test window.
2. **A flat 0.94–0.95 does not fix it.** It matches the raw model's average (94.5%) and so inherits its error: +3.3 pp and 8.5x forward. My reading of why: 0.945 is about right for legs *priced* 90c+ (they hit 93.7–94.6%, §3.2), but the claim applies it to legs the *model* rates 90%+, which is a different and weaker set.
3. **A flat number that is right on average is still a bad price.** The expanding flat value is level-correct (+0.2 pp) and has the same Brier as the raw model (0.0804), because it cannot tell an 82c leg from a 97c leg.
4. **The ask alone leaves 1.4 pp.** It is the half-spread, the same G1 gap.
5. **`min(model, ask)` and the mid are both calibrated within 0.6 pp in both windows** and within 0.0002 of each other in Brier. `min(model, mid)` is the conservative choice: it under-claims by 0.3–0.6 pp, so joint probabilities built from it err low (J60 0.60–0.70) instead of high.

### 3.2 Why: the legs where model and market disagree

| NCAAB legs with model 90%+ | Dec 3–16: legs | model | ask | hit | Dec 17–23: legs | model | ask | hit |
|---|---|---|---|---|---|---|---|---|
| Ask 90c+ (kept by a price floor) | 2,719 | 94.81 | 95.52 | **94.56** | 1,014 | 95.27 | 95.55 | **93.69** |
| Ask under 90c (dropped) | 614 | 93.10 | 83.07 | **79.15** | 291 | 93.26 | 82.34 | **82.47** |
| Model more than 5 pp above mid | 807 | 94.92 | 85.71 | 82.65 | 384 | 95.07 | 85.14 | 84.38 |
| Model 0–5 pp above mid | 1,438 | 95.45 | 94.83 | 93.74 | 495 | 95.64 | 94.68 | 93.54 |
| Model at or below mid | 1,088 | 92.93 | 96.69 | 95.77 | 426 | 93.64 | 96.93 | 94.60 |

When the model says 93% and the market says 82c, the leg hits 79–82%. The market is right both times. As a selection rule this is the largest hit-rate effect in the report: **requiring the ask to be 90c+ as well as the model lifts the NCAAB 90%+ set from 91.2% to 93.7% forward (+2.5 pp) and from 91.7% to 94.6% in training (+2.8 pp).** The dropped legs as a whole hit 79.2% and 82.5%.

By family in the test window:

| Family | Legs | Hit | Raw model | Brier raw | Brier min(model, ask) | Brier mid | Kept (ask 90c+): legs, hit | Dropped: legs, hit |
|---|---|---|---|---|---|---|---|---|
| Spread | 762 | 90.94 | 94.97 | 0.08280 | 0.07547 | 0.07483 | 614, 94.46 | 148, 76.35 |
| Total | 504 | 91.47 | 94.60 | 0.07780 | 0.07755 | 0.07811 | 373, 92.49 | 131, 88.55 |
| Moneyline | 39 | 92.31 | 94.82 | 0.06970 | 0.07373 | 0.07462 | 27, 92.59 | 12, 91.67 |

Spreads carry the gain. On totals the three numbers scored the same in the test window (in training the price beat the model on totals too: 0.0835 against 0.0882), and the dropped totals still hit 4 pp below the kept ones. For NCAAB tail-total boosters the rule is neutral to helpful, never harmful.

### 3.3 Other sports

| Sport, model 90%+ | Window | Legs | Hit | Raw model − hit (SE) | Ask − hit | Mid − hit | J60 raw | Brier raw / mid |
|---|---|---|---|---|---|---|---|---|
| NBA | Dec 3–16 | 1,886 | 92.84 | +0.62 (0.42) | +1.04 | +0.15 | 1.46 | 0.06609 / 0.06621 |
| NBA | Dec 17–25 | 1,259 | 93.49 | +0.04 (1.04) | +0.51 | −0.49 | 1.01 | 0.06087 / 0.06074 |
| NHL | Dec 3–16 | 486 | 90.53 | +1.90 (0.87) | +1.55 | +0.65 | 3.45 | 0.08604 / 0.08569 |
| NHL | Dec 17–21 | 56 | 96.43 | −3.54 (1.84) | −3.79 | −4.64 | 0.11 | 0.03462 / 0.03477 |

In NBA no tracked leg has the model at 90%+ with the ask under 90c: the production calibrated probability is already price-anchored there, so `min(model, mid)` changes NBA numbers by about half a point and changes no selection. NHL's model was 1.9 pp high before Dec 17 (3.5x over 60 legs) and the mid cut that to 0.65; the 56 forward legs are the hot NHL NO run of §2.1. NFL, NCAAF, MLB: no tracked legs with model probabilities, so the rule is untested there and adopted by default (the price is on file for every leg; the model's calibration is not).

### 3.4 Placed legs with a model probability

| Sport | Window | Legs | Dates | Hit | Raw model − hit | Ask − hit | J16 raw | J16 ask |
|---|---|---|---|---|---|---|---|---|
| NBA | Dec 1–16 | 147 | 3 | 89.80 | +2.30 | +1.81 | 1.50 | 1.36 |
| NBA | Dec 17–25 | 428 | 4 | 90.42 | +2.17 | +2.58 | 1.46 | 1.56 |
| NCAAB | Dec 1–16 | 121 | 6 | 84.30 | +9.81 | +7.40 | 5.79 | 3.80 |
| NHL | Dec 1–16 | 32 | 2 | 93.75 | −1.38 | −2.64 | 0.79 | 0.63 |

The placed samples are thin and selected, but they point the same way: on the legs we actually bought, the model's 90%+ label over-claimed by 2 pp in NBA and 10 pp in NCAAB, and in NCAAB the price was closer than the model.

### 3.5 Does the rule pick a better 16?

One leg per game (the best by each score), top 16 per slate, slates with at least 16 games:

| Pool | Window | Slates | Rank by raw model: hit, all-16 slates | Rank by ask or mid | Rank by min(model, mid) |
|---|---|---|---|---|---|
| NCAAB | Dec 3–16 | 11 | 92.61% (163/176), 3 | 98.30% (173/176), 8 | 98.30%, 8 |
| NCAAB | Dec 17–23 | 4 | 100% (64/64), 4 | 96.88% (62/64), 3 | 92.19% (59/64), 1 |
| NBA + NCAAB + NHL | Dec 3–16 | 12 | 92.71% (178/192), 3 | 97.92% (188/192), 8 | 97.92%, 8 |
| NBA + NCAAB + NHL | Dec 17–25 | 6 | 98.96% (95/96), 5 | 97.92% (94/96), 4 | 93.75% (90/96), 1 |

Ranking by price beat ranking by model by 5 pp in training and lost by one leg in the test window. Over all 18 slates: model 94.8% (273/288), price 97.9% (282/288). `min(model, mid)` as a **ranking** key was the worst forward (6 misses in 96). So the promoted rule is for pricing a ticket and for qualifying a leg as 90%+; ranking among qualified legs should use the mid. No NBA or NHL slate in the panel had 16 games with a tracked leg, so this table says nothing about single-sport NBA or NHL selection.

### 3.6 Dabble 16-leg slips

| Window | Legs | Source | Mean claimed | Hit | Claimed − hit | Brier | J16 |
|---|---|---|---|---|---|---|---|
| Oct 21 – Nov 14 | 350 | Raw model | 66.86 | 58.86 | +8.00 | 0.2503 | 6.67 |
| Oct 21 – Nov 14 | 446 | Walk-forward engine | 62.83 | 62.33 | +0.50 | 0.2311 | 0.99 |
| Nov 15 – Dec 11 | 386 | Raw model | 66.31 | 67.36 | −1.05 | 0.2159 | 0.63 |
| Nov 15 – Dec 11 | 386 | Dabble no-vig price | 64.08 | 67.36 | −3.27 | **0.2128** | 0.37 |
| Nov 15 – Dec 11 | 338 | Builder estimate | 65.34 | 67.46 | −2.11 | 0.2128 | 0.48 |

The raw model overstated a 16-leg Dabble slip 6.7x through Nov 14 and under-stated it afterwards. The sign flipped, so no constant shrink is supported; the market number has the lower Brier in the later window, as it does on Kalshi. Dabble legs sit at 60–85%, so the 90% floor part of the rule does not apply; only "price the slip at the market number, not the raw model" carries over, and CLA-111 already specifies that engine.

**G2 verdict: confirmed in direction, corrected in form. PROMOTE `p_joint = min(model, mid)` and the price-qualified 90% floor. REJECT the flat 0.94–0.95.**

---

## 4. G3 — "RFQ fill-to-fair falls with leg count and same-game concentration"

"Keep" below is paid multiple divided by posted multiple (the product of leg asks divided by the fill price). Pregame core-sport fills with every leg ask known.

### 4.1 Raw medians

| Sports on ticket | To Dec 16: fills | median keep | median posted | Dec 17–26: fills | days | median keep | median posted | cost |
|---|---|---|---|---|---|---|---|---|
| 1 | 43 | 0.812 | 455x | 19 | 4 | 0.799 | 128x | $49 |
| 2 | 45 | 0.716 | 347x | 60 | 7 | 0.585 | 314x | $153 |
| 3 or more | 47 | 0.566 | 142x | 20 | 2 | 0.471 | 1,280x | $25 |

| Legs on ticket | To Dec 16: fills | median keep | median posted | Dec 17–26: fills | median keep | median posted |
|---|---|---|---|---|---|---|
| 25 or fewer | 48 | 0.722 | 151x | 23 | 0.766 | 145x |
| 26–50 | 62 | 0.622 | 199x | 53 | 0.655 | 228x |
| 51 or more | 25 | 0.606 | 688x | 23 | 0.259 | 1,799x |

| Posted multiple | To Dec 16: fills | median keep | Dec 17–26: fills | median keep |
|---|---|---|---|---|
| under 25x | 17 | 1.000 | 6 | 1.016 |
| 25–100x | 23 | 0.724 | 22 | 0.836 |
| 100–300x | 32 | 0.679 | 18 | 0.779 |
| 300–1,000x | 30 | 0.659 | 17 | 0.625 |
| 1,000–3,000x | 26 | 0.534 | 23 | 0.434 |
| 3,000x and up | 7 | 0.116 | 13 | 0.176 |

On Dec 1–16 alone my medians are 0.959 / 0.719 / 0.566 for 1 / 2 / 3+ sports (117 fills), the same ordering as the note's 0.860 and 0.514. **The raw ordering replicates forward**: 0.80, 0.59, 0.47. But the forward 3-sport tickets were posted at a median 1,280x against 128x for single-sport tickets, and keep falls with posted multiple in every row of the third table in both windows.

### 4.2 Controlled walk-forward test

Fit on fills through Dec 16: the mean log keep in each posted-multiple bucket (0.971, 0.691, 0.716, 0.616, 0.447, 0.084 as ratios). Then, on the 99 fills of Dec 17–26, the residual against that control:

| Group | Training residual (SE), fills | Test residual (SE), fills, days |
|---|---|---|
| 1 sport | +0.120 (0.096), 43 | **+0.269 (0.061)**, 19, 4 |
| 2 sports | +0.087 (0.089), 45 | +0.027 (0.106), 60, 7 |
| 3 or more sports | **−0.193 (0.053)**, 47 | −0.101 (0.259), 20, 2 |
| 25 or fewer legs | +0.031 (0.090), 48 | +0.193 (0.073), 23, 3 |
| 26–50 legs | −0.010 (0.060), 62 | +0.067 (0.067), 53, 6 |
| 51 or more legs | −0.033 (0.129), 25 | −0.141 (0.241), 23, 4 |
| At most 3 legs from one game | +0.139 (0.077), 45 | +0.242 (0.150), 17, 2 |
| 4–6 from one game | +0.071 (0.110), 47 | +0.070 (0.056), 19, 4 |
| 7 or more from one game | **−0.223 (0.063)**, 43 | −0.011 (0.139), 63, 6 |

Forward prediction error (root mean square of log keep, 99 test fills):

| Predictor, fit on fills to Dec 16 | Test error |
|---|---|
| One overall mean | 0.807 |
| Posted-multiple bucket | **0.537** |
| + sport-count adjustment | 0.530 |
| + leg-count adjustment | 0.534 |
| + legs-per-game adjustment | 0.555 |

Reading:

- **Posted multiple is the pricing variable.** It removes a third of the forward error by itself. The test-window fills as a whole sat +0.05 (SE 0.11) against the training control: the curve held.
- **Sport count adds 1.3%.** The three-sport discount was clear in training (−0.19, SE 0.05) and is half the size with five times the error forward (two days). The stable part is at the other end: **single-sport tickets filled 13% above the control in training and 31% above forward** (+0.27, SE 0.06, 19 fills on 4 days). That is worth a shadow line, not a rule.
- **Leg count has no effect beyond posted multiple** in training (three residuals within 0.03 of zero) and an unresolved gradient forward (SE 0.24 on the long tickets).
- **Same-game concentration does not replicate.** The −0.22 for 7+ legs from one game became −0.01 on 63 forward fills, and using it made forward error worse. CLA-175, CLA-176 and CLA-177 reached the same conclusion from other angles.

### 4.3 The hit-rate side: do multi-sport tickets miss more?

Fully priced, fully graded tickets. "Expected misses" is the sum of (1 − ask) over the ticket's legs.

| Window | Sports | Tickets | Days | Mean legs | Expected misses at ask | Realized misses | Excess | All-hit expected (independent) | All-hit realized | At most 1 miss | Staked |
|---|---|---|---|---|---|---|---|---|---|---|---|
| to Nov 30 | all | 160 | 25 | 29.3 | 4.76 | 4.61 | −3% | 6.80 | 5 | 25 | $277 |
| Dec 1–16 | all | 122 | 10 | 35.0 | 4.66 | 5.24 | +12% | 5.25 | 2 | 12 | $171 |
| Dec 17–26 | all | 131 | 7 | 43.0 | 5.14 | 6.21 | **+21%** | 2.73 | **0** | 6 | $297 |
| Dec 1–16 | 1 | 26 | 9 | 33.8 | 4.14 | 4.12 | 0% | 3.41 | 1 | 7 | $47 |
| Dec 1–16 | 2 | 41 | 7 | 31.3 | 4.83 | 5.34 | +11% | 0.60 | 0 | 2 | $49 |
| Dec 1–16 | 3+ | 55 | 5 | 38.3 | 4.77 | 5.69 | +19% | 1.25 | 1 | 3 | $74 |
| Dec 17–26 | 1 | 43 | 5 | 40.1 | 4.35 | 4.63 | +6% | 1.94 | 0 | 5 | $80 |
| Dec 17–26 | 2 | 64 | 6 | 42.3 | 5.23 | 6.58 | +26% | 0.68 | 0 | 1 | $175 |
| Dec 17–26 | 3+ | 24 | 3 | 50.0 | 6.29 | 8.04 | +28% | 0.11 | 0 | 0 | $42 |

Two things stand out. First, tickets grew (29 to 43 legs) while their legs fell further below the asks, so the ask-implied count of all-hit tickets fell from 6.8 to 2.7 and the realized count from 5 to 0. Second, multi-sport tickets ran 11–28% more misses than their asks implied in both December windows, single-sport tickets 0–6%. I do not read the second as a sport-count effect: the December excess sits in NCAAB lines before Dec 17 and in NBA protected floors after (§6.1), and those legs were on the mixed tickets. Tickets on one slate share most of their legs (an earlier brief found 61% of misses duplicated across tickets), so the effective sample is days, 5 and 3 for the 3+ rows.

**G3 verdict: the description is accurate, the attribution is not.** Fill quality falls with posted multiple. Neither sport count nor same-game concentration earns a place in a pricing rule on forward data. Nothing in G3 changes a leg's hit rate.

---

## 5. G4 — "Recent wins are conditional only (NBA NO miss0 +5.90 pp)"

"Zero-reach" below: an NBA NO leg where the player has not reached the rung in any of the last 20 played games (at least 10 games of history). Legs asked 80c or more.

### 5.1 The slice against its ask

| NBA NO legs | Dec 3–16: legs | ask | hit | hit − ask (SE) | return | Dec 17–25: legs | ask | hit | hit − ask (SE) | return | Dec 26: legs | hit − ask (game SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Zero-reach, tracked | 689 | 92.60 | 91.58 | −1.02 (0.86) | −1.60% | 438 | 93.42 | 95.43 | **+2.02 (1.24)** | +1.70% | 77 | −1.12 (3.58) |
| Zero-reach, placed on a ticket | 151 | 90.21 | 88.08 | −2.13 (2.04) | −3.02% | 69 | 91.04 | 94.20 | +3.16 (2.39) | +2.83% | — | — |
| Zero-reach, not placed | 538 | 93.28 | 92.57 | −0.71 (0.88) | −1.21% | 369 | 93.86 | 95.66 | +1.80 (1.09) | +1.50% | — | — |
| Zero-reach, not points, ask 94c or less | 306 | 89.84 | 88.89 | −0.95 (1.30) | −1.74% | 171 | 90.71 | 95.32 | **+4.61 (1.69)** | +4.41% | 32 | +3.44 (3.57) |
| All other NO legs | 2,380 | 88.25 | 86.22 | −2.03 (0.90) | −3.08% | 2,024 | 88.53 | 86.51 | −2.01 (1.53) | −3.03% | 306 | +0.24 (1.88) |

- The tracked slice went from −1.0 pp to +2.0 pp to −1.1 pp. Pooled over all 1,204 legs it is **+0.1 pp**. The +5.90 pp on 105 selected legs does not appear in any window of my rebuild, and the placed slice is not better than the unplaced one in training (−2.1 against −0.7).
- The sub-rule FBQ-024 found best on held-out legs (not points, ask 94c or less) is the one cell that is positive forward twice: +4.6 (SE 1.7) and +3.4 on Dec 26. It was −0.95 in training on 306 legs. Pooled over 509 legs: +1.2 pp. One positive window in three is not a confirmation.

### 5.2 The slice against other NO ceilings

A flag can be useful for choosing between ceilings even if it beats no ask. At 90c+:

| NO ceilings at 90c+ | Dec 3–16 | Dec 17–25 | Dec 26 | All 18 dates |
|---|---|---|---|---|
| Zero-reach: legs, hit − ask | 522, −0.14 (0.57) | 358, +1.17 (0.90) | 61, −3.26 (3.89) | 941, +0.17 |
| Reached at least once: legs, hit − ask | 965, −1.77 (0.84) | 881, −1.62 (1.95) | 132, +2.25 (2.27) | 1,978, −1.44 |
| Contrast, date-weighted (SE) | +1.64 (1.05), 9 of 11 dates positive | +2.69 (1.47), 4 of 6 | −5.51 | **+1.59 (0.95)**, 13 of 18 |

(The window columns are recomputed from per-date gaps rounded to 0.1 pp, so they differ from the exact pass by a few hundredths.) Through Dec 25 the contrast was +2.08 (SE 0.88) and had the same sign in both windows, which looked like a usable ceiling-quality flag. Dec 26 reversed it: five of 61 zero-reach ceilings missed. With that date the pooled contrast is +1.6 pp at 1.7 standard errors. It goes to shadow as flag F1 with a fixed test (§8.4).

**G4 verdict: the claim is confirmed (the wins were conditional). The slice is rejected as an edge and as a staking reason.**

---

## 6. The brief's priority segments

### 6.1 Protected star floors

`*PROT` YES legs placed Dec 17–26 (at 90c+: 354 NBA legs and 25 NFL legs), by ask:

| Ask band | Legs | Dates | Mean ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| under 85c | 195 | 6 | 80.48 | 71.79 | −8.69 (1.90) |
| 85–89c | 204 | 5 | 87.04 | 83.33 | −3.71 (1.60) |
| 90–92c | 160 | 5 | 91.06 | 86.25 | −4.81 (1.75) |
| 93–95c | 128 | 5 | 93.80 | 84.38 | −9.43 (1.79) |
| 96c and up | 91 | 4 | 97.49 | 100.00 | +2.51 (0.27) |
| All | 778 | 6 | 88.56 | 83.16 | −5.40 (0.93) |

By date at 90c+: Dec 21 86.0% against 92.5c (114 legs); Dec 23 88.8% against 93.9c (107); Dec 25 89.2% against 93.2c (37); Dec 26 92.2% against 94.4c (116). Below the ask on every date. By series at 90c+: points −8.9 (55 legs), assists −5.8 (69), rebounds −3.5 (SE 1.0, 163), threes −2.0 (56). Unprotected NBA YES props placed in the same window: −0.8 (SE 1.7, 117 legs at 90c+); tracked standard YES props −1.8 (SE 0.9, 397 legs).

This is G2's mechanism again. A protected ask includes the price of the protection, so it is higher than the leg's chance of hitting; treating it as a probability over-claims. CLA-171 measured that `*PROT` legs reaching 90c only through that premium hit about 80%, and CLA-178 found a 95c floor chosen on Dec 21–23 held on Dec 24–26. The 96c+ row here agrees (91 of 91).

Consequences, all within the standing rules (`*PROT` stays on every YES prop):

- In parlay math a `*PROT` YES leg takes the **mid of its standard twin market** as `p_joint`, not its own ask. Where no twin quote exists it takes the ask, and the shadow log records `ask − 0.05` beside it for protected legs asked under 96c.
- A protected floor counts as a 90%+ leg only on its twin's price. In practice that points the builder at protected floors asked 96c+ and away from the 90–95c band, where 288 legs hit 85.4% against 92.3c.
- Five or six dates. The haircut size is a shadow quantity (flag F3); the twin-mid rule is promoted because it is the G2 rule applied to a leg whose own ask is known to carry a premium.

### 6.2 NO ceilings

Placed NO ceilings at 90c+ (Dec 17–26) by band: 90–92c +0.54 (SE 1.47, 261 legs); 93–95c −0.82 (1.17, 229); 96c+ −0.72 (0.88, 127). By sport: NBA −1.16 (1.15, 435); NHL +2.87 (2.21, 128); NFL +0.04 (0.57, 54). They are calibrated to their asks within a point, as before. None of G1–G4 raises their hit rate; F1 and F2 are the only leads.

On exposure caps: when the zero-reach ceiling a builder wants is at its cap, the standing rule applies unchanged. Move to a different player's ceiling; do not step down to a tighter rung on the same player. The tracked data are consistent with the rule: a tighter rung on the same player is more often a "reached at least once" leg, and those ran 1.4 pp under their asks. I did not test rung-switching directly.

### 6.3 Right-tail breakouts and tail-total boosters

- Placed tail legs at 90c+, NO side: +1.90 (SE 1.53, 147 legs) in Dec 1–16, +0.39 (2.42, 64) in Dec 17–26. YES side (total or team total over a low line): −6.05 (4.21, 97), then −3.11 (5.42, 27). Forward by sport, both sides: NBA −1.62 (5.0, 42 legs), NHL +1.25 (16), NFL 6 of 6, NCAAB −2.85 (26 legs, one date).
- Tracked NCAAB totals at 90c+: −1.38 then −2.11. The price-qualified floor (§3.2) is the only tested rule that helps: it removes the totals the market prices under 90c, which hit 79.6% and 88.6%.
- Right-tail breakout legs (YES on a high rung) are not 90%+ legs and no claim in the topic concerns them. Nothing here changes the CLA-082 and CLA-083 conclusion that ceiling flags work as NO-ceiling vetoes, not as YES tilts.
- "Independent" boosters: independence is a pricing fact under 20x posted, not a hit-rate signal (CLA-176). §4 adds that same-game concentration carries no forward price penalty that a rule could exploit.

### 6.4 Dabble 16-leg accuracy

§3.6. Price each slip at the Dabble no-vig number (or a sharp book where recorded), keep exactly 16 legs, and do not apply a Kalshi-style 90% floor to legs that sit at 60–85%. The raw model's 6.7x overstatement of a 16-leg slip through Nov 14 is the Dabble form of G2.

### 6.5 Combo multiplier efficiency

§4. The only forward-stable lever is the posted multiple. Median fill kept 0.78–1.02 of posted under 300x and 0.18–0.43 above 1,000x in the forward window. A ticket should be sized to the lowest posted multiple that reaches its payout rung; splitting by sport or thinning same-game legs is not supported as a way to improve the fill.

### 6.6 Pre-bet and post-mortem auditing

The single most useful audit number this brief produced is **expected misses at `p_joint` against realized misses**, per ticket and per slate (§4.3). On Dec 17–26 the asks implied 5.14 misses per ticket and 6.21 came in. A pre-bet audit should print "expected misses 5.1, chance of at most one miss X%" for each ticket, and the post-mortem should track the realized-to-expected ratio slate by slate. I did not compute the ratio per slate, so I cannot say on which date it would first have raised an alert.

---

## 7. What did not survive, in one place

| Idea | Why it is rejected |
|---|---|
| Replace NCAAB 90%+ probabilities with 0.94–0.95 | +3.3 pp and 8.5x over 60 legs forward; same error as the raw model |
| Fit a level shift to the ask | Loses to the mid in both large test cells |
| A learned flat value for 90%+ legs | Level-correct, Brier as bad as the raw model |
| Rank the top 16 by min(model, mid) | Worst ranking forward (93.8% against 97.9% by mid) |
| Three-sport discount as a pricing rule | −0.10 (SE 0.26) forward; 1.3% error gain |
| Same-game concentration discount | −0.22 in training, −0.01 forward; forward error worse |
| Leg-count term beyond posted multiple | Flat in training, unresolved forward |
| NBA NO zero-prior-miss as an edge | +0.1 pp pooled over 1,204 legs |
| "Real tickets beat the ask" (NBA +0.41 pp, Dec 1–16) | −2.4 pp (SE 0.3) on 948 placed NBA legs at 90c+ forward |

---

## 8. Implementable specification

### 8.1 Feature definitions

All inputs are known at the decision time.

| Name | Definition |
|---|---|
| `ask`, `bid` | Own-side best ask and bid in dollars at the decision time. For a NO leg these are the NO-side quotes |
| `width` | `ask − bid`. A leg with `width > 0.05` is not priced and cannot be a 90%+ leg |
| `mid` | `(ask + bid) / 2`; if no bid is on file, `ask − 0.01` |
| `model_p` | Production calibrated probability for the side, if one exists |
| `twin_mid` | For a `*PROT` leg: the `mid` of the standard market on the same player, stat and rung, same timestamp. Null if not quoted or wider than 5c |
| `p_joint` | **R1.** `min(model_p, mid)`; `mid` when there is no model. For a `*PROT` leg, `mid` is replaced by `min(mid, twin_mid)` when the twin exists |
| `is_90` | **R2.** `ask ≥ 0.90` and `p_joint ≥ 0.89` and `width ≤ 0.05` |
| `rank_key` | `mid` (not `p_joint`); ties broken by narrower width |
| `exp_miss` | Per ticket: `Σ (1 − p_joint)` over legs |
| `p_le1` | Per ticket: probability of at most one miss, treating legs as independent at `p_joint`, with same-player legs merged to their hardest rung first |
| `zero_reach` | **F1 input.** NO ceiling, at least 10 played games in the last 20, and the player's maximum of that stat over those games is below the rung |
| `keep_pred` | Posted-multiple control: 0.97 under 25x, 0.69 at 25–100x, 0.72 at 100–300x, 0.62 at 300–1,000x, 0.45 at 1,000–3,000x, 0.08 above (fills to Dec 16; refit monthly) |

### 8.2 Thresholds

| Rule | Value | Source |
|---|---|---|
| Probability carried into parlay math | `p_joint`, never a constant, never the raw model alone | §3.1 |
| A leg may be labelled 90%+ | `is_90` | §3.2 |
| Maximum quote width for a priced leg | 5c | CLA-125, CLA-174 |
| `*PROT` YES legs | `p_joint` from the twin mid; shadow haircut 5c under a 96c ask when no twin | §6.1 |
| Ranking inside the qualified pool | by `mid` | §3.5 |
| Pre-bet audit flag | print `exp_miss` and `p_le1`; warn when `exp_miss` at `p_joint` exceeds `exp_miss` at the builder's own numbers by more than 1.0 | §4.3 |
| Exposure cap reached on a ceiling | switch player; never a tighter rung on the same player | standing rule |

### 8.3 Pseudocode

```
for each candidate leg L at decision time t:
    if L.sport not in {nba, nfl, nhl, ncaab, ncaaf, mlb}: skip
    if L.ask is None: skip
    L.mid = (L.ask + L.bid)/2 if L.bid else L.ask - 0.01
    if L.bid and L.ask - L.bid > 0.05: L.p_joint = None; continue      # not priced
    anchor = L.mid
    if L.is_prot_yes and L.twin_mid is not None: anchor = min(anchor, L.twin_mid)
    L.p_joint = min(L.model_p, anchor) if L.model_p is not None else anchor
    L.is_90 = (L.ask >= 0.90) and (L.p_joint >= 0.89)

build ticket:
    pool = [L for L in candidates if L.is_90 and passes existing gates]
    sort pool by L.mid descending
    for L in pool:
        if L is a NO ceiling and exposure(L.player, L.rung) at cap:
            continue          # next player; do NOT substitute a tighter rung
        add L
    every YES player prop on the ticket is its *PROT market   # unchanged
    Protected Picks enabled                                    # unchanged

audit ticket T before placement:
    T.exp_miss = sum(1 - L.p_joint for L in T.legs)
    T.p_le1    = poisson_binomial_le1([L.p_joint for L in hardest_rung_per_player(T.legs)])
    T.keep_pred = control[posted_bucket(1 / prod(L.ask))]
    log shadow row (8.5); never block on a shadow flag

post-mortem per slate:
    ratio = sum(realized misses) / sum(T.exp_miss)      # by ticket and by unique leg
    alert if the unique-leg ratio exceeds 1.25 on two consecutive slates of 150+ legs
```

Prototype Python: `CLA-184_scripts/cla184_gap_monitor.py` (`p_joint`, `counts_as_90`, `zero_reach`, date-clustered scoring, the joint-overstatement statistic, a self-test). It has **not been run**; run `--selftest` first.

### 8.4 Shadow flags and promotion tests

| Flag | Definition | Evidence so far | Promote when | Kill when |
|---|---|---|---|---|
| F1 zero-reach ceiling | `zero_reach == 1` among NO ceilings asked 90c+ | Contrast against other ceilings +1.59 pp (SE 0.95), 18 dates; reversed on Dec 26 | 25 further NBA slates **and** 800 further flagged legs; date-weighted contrast at least +1.5 pp with a one-sided 95% lower bound above 0; positive on at least 60% of slates. Use: tie-break toward zero-reach ceilings, no stake change | Contrast below +0.5 pp after the same sample |
| F2 NHL points NO | NHL points NO asked 90–96c, width at most 5c | +4.3 pp on 149 legs (4 dates) after −0.9 on 466 | 20 further NHL slates and 400 legs; hit − mid at least +1.5 pp with lower bound above 0. Use: preferred NO-ceiling pool | Hit − mid below +0.5 pp |
| F3 protected-floor haircut | `*PROT` YES asked under 96c: realized hit minus ask, and minus twin mid | −4.6 pp at 90c+ (5 dates); 96c+ 91 of 91 | 15 further slates and 400 legs under 96c; if hit − twin mid is within ±1.0 pp, the twin-mid rule is confirmed and the 5c fallback haircut is adopted where no twin exists | If hit − ask rises above −1.5 pp, drop the fallback haircut |
| F4 single-sport fill | Log keep minus `keep_pred` for one-sport tickets | +0.12 then +0.27 (SE 0.06), 62 fills | 60 further single-sport fills on 10 days with mean residual at least +0.10 and lower bound above 0. Use: tie-break in ticket construction only | Residual below +0.05 |

R1 and R2 are promoted now. They are monitored with a rollback test: on each rolling 15 slates, the Brier score of `p_joint` on all priced candidate legs must not exceed the Brier of the raw model where one exists, and `claimed − hit` on `is_90` legs must stay inside ±1.5 pp. Two consecutive failing windows return the rule to shadow.

Sample-size note. The 18 dates behind F1 give a per-date standard deviation of the contrast of about 4.0 pp, so a +1.5 pp contrast reaches a one-sided 95% test at about 20 dates and the 25-slate requirement leaves margin. Results from these tests should be read against the count of flags being tracked (four), not one at a time.

### 8.5 Shadow output schema

One JSON object per leg per ticket build, appended to a dated JSONL file (suggested path `research/claude_architect/shadow/cla184_legs_YYYY-MM-DD.jsonl`; it does not exist yet):

```json
{
  "ts": "2026-12-28T16:02:11-08:00",
  "slate": "2026-12-28",
  "ticket_tag": "D28_80_250X",
  "ticket_stake_usd": 2.50,
  "ticket_posted_multiple": 252.4,
  "ticket_n_legs": 41,
  "ticket_n_sports": 2,
  "ticket_exp_miss_builder": 3.9,
  "ticket_exp_miss_pjoint": 5.2,
  "ticket_p_le1_pjoint": 0.034,
  "ticket_keep_pred": 0.72,
  "market": "KXNBAREB-26DEC28BOSNYK-NYKJHART3-12",
  "side": "no",
  "sport": "nba",
  "cls": "NO_CEIL",
  "ask": 0.94, "bid": 0.92, "width": 0.02, "mid": 0.93,
  "model_p": 0.951,
  "twin_mid": null,
  "p_builder": 0.951,
  "p_joint": 0.93,
  "is_90": true,
  "f1_zero_reach": 1, "l20_n": 20, "l20_max": 11, "thr": 12,
  "f2_nhl_no": 0,
  "f3_prot_under_96": 0, "p_joint_prot_shadow": null,
  "f4_single_sport": 0,
  "graded": null, "y": null, "fill_price": null, "keep": null
}
```

`graded`, `y`, `fill_price` and `keep` are filled by the post-mortem job. Stakes are in dollars. One line per slate goes to a summary file: legs, `Σ exp_miss` at builder and at `p_joint`, realized misses, the ratio, and each flag's running contrast with its standard error.

### 8.6 Promotion criteria for R1 and R2 (met, with the evidence)

| Criterion, fixed before reading the test window | Result |
|---|---|
| Forward calibration of the rule's number within ±1.0 pp on at least 1,000 legs | NCAAB −0.28 pp (1,305 legs); NBA −0.55 pp (1,259 legs) |
| Forward Brier no worse than the raw model's in every sport with at least 1,000 test legs | NCAAB 0.07619 against 0.08048; NBA 0.06078 against 0.06087 |
| Forward J60 between 0.5 and 1.5 | NCAAB 0.70; NBA 0.69 |
| The floor rule's kept set hits at least 2 pp above the dropped set in training and in test | 94.6 against 79.2; 93.7 against 82.5 |
| No sport where the rule lowers the hit rate of the 90%+ set | NBA unchanged (no leg re-labelled); NHL kept 98.0% against dropped 85.7% (7 legs) |

**These criteria were written after the test tables had been computed.** They were not registered before this run, so the table describes what the rule achieved; it is not a pre-registered test that the rule passed. The rollback test in §8.4 is the forward check.

---

## 9. Open items

1. **Twin-mid coverage.** I did not join `*PROT` legs to their standard twins in this run; §6.1's twin-mid rule rests on CLA-171's measurement and on the band table here. The first shadow week should report what share of protected legs have a tight twin quote.
2. **NFL, NCAAF, MLB.** No tracked legs with model probabilities. R1 and R2 are adopted there by default and unverified.
3. **The 105-leg set behind +5.90 pp.** Not reproduced (limit 3). If FBQ-024's leg file is converted to JSONL, the forward table in §5.1 can be re-run on the exact definition in one command.
4. **One-miss collection.** No fill or payout from it is on disk, so `p_le1` cannot be checked against money.
5. **Production state.** I did not audit `preplacement_gate.py` for how it currently combines model probability and price. The owner of that file should check whether R1 is already in effect for NBA (the tracked NBA numbers suggest it is) and where NCAAB and model-only legs enter.
6. **Queue hygiene.** This brief's title is a section heading. Its neighbours "Source status this run", "Not found" and "Verdict" (CLA-185 to CLA-187) have no testable content and will each cost a worker unless removed.

---

## Appendix. Files written

- `research/claude_architect/reports/CLA-184_scripts/README.md` — the programs (printed with output fields trimmed; the trimmed text was not re-run), input paths and golden values.
- `research/claude_architect/reports/CLA-184_scripts/cla184_gap_monitor.py` — shadow prototype, not executed.

No extract files were written; every table reads the existing panels named in §1.2.
