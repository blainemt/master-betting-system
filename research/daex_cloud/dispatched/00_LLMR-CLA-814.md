# [Rerouted from Claude] CLA-814: Leg-Selection Rules: Follow-through on report: CLA-782 — Walk-Forward Validation: follow-through on CLA-751 (Cross-Sport Transfer of CLA-718 Leg-Selection Rules; CLA-689 / CLA-653  (pass 3)

Original Claude job id: CLA-814

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-782 — Walk-Forward Validation: follow-through on CLA-751 (Cross-Sport Transfer of CLA-718 Leg-Selection Rules; CLA-689 / CLA-653 live and sharp-market integration), pass 3. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-782_walk_forward_validation_follow_through_on_report_cla_751_cro.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-782_walk_forward_validation_follow_through_on_report_cla_751_cro.md =====
# CLA-782 — Walk-Forward Validation: follow-through on CLA-751 (Cross-Sport Transfer of CLA-718 Leg-Selection Rules; CLA-689 / CLA-653 live and sharp-market integration), pass 3

Claude Architect, Worker 8. Written 2026-12-28, 10:39 to about 11:35 AM PT. Research, spec and prototype only.

**What I did not do.** I placed no orders and created or accepted no RFQs. I opened no SQLite database, `-wal`/`-shm` file or parquet file. I edited no production code, restarted nothing, made no git commits and did not push. I printed no secrets.

**Holdout.** Every graded row is from a game dated 2026-12-26 or earlier:
- NFL 2026 season: weeks 1–15 only; week 16 is dropped whole.
- NHL box scores: 7 games dated 2026-12-27 are dropped.
- Ledger and tracker: `slate_date < 2026-12-27`.

Dec 27+ stays sealed.

**Runner limits.** `python3` needs approval in this runner, so it was not used. Every number comes from inline `jq`, and the programs are in `CLA-782_scripts/README.md`. The Python in §7 has **never been executed**.

**Personas.**
- **Devon** built the two box-score twins, the ticket walk-forward and the rule table.
- **Maya**'s objections are inline (*Maya:*) and in §9.
- **Sora**'s note is §10.

---

## 0. Verdict

CLA-751 left three testable items without new outcome data:
- **U-NFL-SCRIPT**, with an explicit gate: "box-score twin on an unselected universe, R ≤ 0.6; kill at R ≥ 0.85";
- **U-NHL-STACK** (same-team NO ceilings miss together, about 2x), plus an unresolved opposing-team cell;
- **S751-N1**, the NHL 85–90c faller lead, which was post-hoc.

It also proposed a `coupling_factor` for tickets. This pass adds two unselected box-score universes (NFL 2020 through 2026 week 15; NHL 2026-27 to Dec 26), a chronological walk-forward of the coupling factor on 252 placed tickets, and a week-by-week walk-forward of S751-N1.

| Item | Result | Verdict |
|---|---|---|
| **U-NFL-SCRIPT** (same-team QB pass leg × receiver leg, opposite directions) | Twin **R = 0.30 (SE 0.04)**, 56 joint misses vs 188.7 expected, 5,807 pairs, 1,729 games. Below 0.5 in **all 7 seasons** (0.18–0.48). Cross-game placebo 0.95. Mirror orientation (QB NO ceiling × WR YES floor) 0.39 (SE 0.05), 7 of 7 seasons. | **Passes the pre-registered CLA-751 gate.** Ready for Blaine's review as a ticket-lint process rule. **Scope narrowed:** QB × receiver only |
| RB × receiver, same team (the "run/pass split" reading) | RB YES rush floor × WR NO ceiling 1.06 (0.10); × WR YES floor 0.91 (0.08); placebo 0.97–0.99 | **No coupling.** U-NFL-SCRIPT must **not** fire on RB × WR pairs |
| **U-NHL-STACK** (same-team NO 2+ points ceilings) | Twin **R = 1.50 (SE 0.12)** on 373 games against a 0.97 placebo (z ≈ 3.8); Nov 1.44, Dec 1.57. NO 3+ × NO 3+: 2.67 (0.60) | **Confirmed on an unselected universe.** Stays log-only; it is a help, not a veto |
| **New: U-NHL-SCRIPT** (same team: YES points floor × teammate NO points ceiling) | Twin **R = 0.63 (SE 0.05)** against 1.04 placebo (z ≈ 6.4); Nov 0.68, Dec 0.57. YES 1+ × NO 3+: 0.46 (0.09) | The sign the unit × direction model predicts, confirmed. **Shadow lint rule; Blaine's review** |
| NHL opposing-team NO ceilings (unresolved in CLA-751) | Twin 0.81 (0.09) against 0.97 placebo. The placed 2.11x is **one game**: NYR–DET Dec 11 gave 12 joint misses against 1.1 expected; dropping the top 3 games gives 0.83 | **Resolved: roughly independent.** The placed excess is a concentration event that T-GAME (≤ 3 legs per game) addresses |
| `coupling_factor` as a ticket-probability adjustment | 252 placed tickets (Dec 1–26, median 35 legs): **2 wins** against Σp = 7.56 under independence and 7.60 with twin coupling. Brier 0.01027 vs 0.01028; log loss 0.0391 vs 0.0393 | **Reject as a probability adjustment.** It is 0.5% of a 3.8x level shortfall. Keep it as an audit field only |
| **S751-N1** (NHL NO points ceilings, 85–90c, mid fell) | Positive in **4 of 4 weeks**: +14.2, +7.2, +8.5, +13.6 pp on 32/58/41/8 legs. On an expanding walk-forward it is positive on 10 of 11 test dates | **Still shadow.** Every date is in the discovery sample, so this shows stability, not out-of-sample proof |
| New lead S782-P1 (NFL cross-team pace) | Opposing QBs on opposite pass directions: 0.72 (0.09) against 0.99 placebo, below 1 in 7 of 7 seasons; z ≈ 2.5 | Log-only lead; below the Holm bar |

**Net for winning legs.**
- No rule here changes any leg's probability: `p_leg` = the tight placement mid in every sport.
- The marginal hit rate of a 90%+ leg, a `*PROT` floor, a NO ceiling or a booster is not improved by anything in this pass.
- What improves is **ticket construction**:
  - **Veto** two pair types that lower P(all hit): NFL same-team QB × receiver in opposite directions, and NHL same-team YES points × NO points.
  - **Stop worrying** about three pair types that are harmless: same-game boosters, NHL SOG floors next to points legs, and RB × WR pairs.
- Both vetoes are process rules. They need Blaine's yes before any live use.

---

## 1. Scope and compliance

- **Sports.**
  - NFL and NHL carry the new tests.
  - NBA appears only through CLA-751's same-player rates (variant B in §4.4).
  - NCAAB, NCAAF and MLB have no new data here. NCAAF and MLB analogs are in §5.
  - No soccer, tennis, UFC or other sport appears.
- **Standing rules built into every rule below:**
  - Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop, with the 96c+ placement-ask rule (R5).
  - No NCAAB on live tickets.
  - Dabble slips are exactly 16 legs; a vetoed leg is replaced, never dropped.
  - A capped safer rung means switch player, never step to a tighter rung.
  - Stakes in dollars; shadow rows carry `shadow_stake_usd: 0.0`.
- **Leakage control.**
  - Twin thresholds come only from the player's **prior** games: last 16 for NFL, last 20 for NHL, at least 6 or 8 prior games.
  - Eligibility uses only prior-game facts. An NFL QB qualifies if he threw at least 15 passes in his previous game for the same team.
  - Expected joint misses use the **season (NFL) or month (NHL) marginal miss rate of each leg type**, so R measures coupling and not level.
  - Placebo pairs take legs from two different games on the same week (NFL) or date (NHL), adjacent in game-id order.
- **Walk-forward.**
  - NFL twin: seven chronological season folds (2020–2026). Thresholds are expanding and rolling, so every fold is forecast-only.
  - NHL twin: November vs December.
  - Tickets: Dec 1–9 vs Dec 10–26.
  - S751-N1: four weekly folds plus an expanding per-date split.
- **Metrics.**
  - Pair cells: pairs, games, joint misses, expected, R, and a game-clustered delta-method SE.
  - Leg cells: hit rate, mid or predicted probability, residual and Brier.
  - Ticket cells: wins, Σp, Brier and log loss.

## 2. What is new in this pass

| CLA-751 open item | This pass |
|---|---|
| U-NFL-SCRIPT rested on 16 selected games; its gate needed an unselected twin | NFL box twin, 22,407 legs and 1,729 games, 7 seasons, 45 pair classes with placebo (§4.1) |
| U-NHL-STACK: tracker 2.26x, failed the thin Dec 22–26 window | NHL box twin, 8,897 legs and 373 games, 30 classes, by month (§4.2) |
| NHL opposing-team cell unresolved (0.72 tracker vs 1.5–1.6 placed) | Twin plus top-game removal on placed pairs (§4.2, §4.3) |
| `coupling_factor` proposed, never tested on outcomes | Ticket-level walk-forward of Brier and log loss (§4.4) |
| S751-N1 window split was 131 IS / 8 OOS legs | Weekly folds and an expanding per-date split (§4.5) |
| — | Twin leg calibration: box quantile floors and Poisson ceilings by bucket (§4.6) |

## 3. Data

| Source | Rows used | Notes |
|---|---:|---|
| `data/raw/nfl_week_2020…2026.csv` (nflverse weekly player stats) | 22,407 twin legs: QBF/QBC 3,104 each, RBF 2,955, WRF/WRC 6,622 each | REG + POST; 2026 weeks 1–15 only. Unselected: every qualifying player, priced or not |
| `data/raw/nhl_box/*.json` (NHL API boxscores) | 8,897 twin legs: PC2 4,929, PC3 1,677, PF1 1,677, SF2 614 | 2026-10-16 to 2026-12-26 (493 games); legs from November on, once each player has 8 prior games |
| `research/loss_autopsy/legs_all.jsonl` | 252 placed tickets (Dec 1–26) with every leg graded or void; NFL/NHL pairs de-duplicated | Ticket wins are recomputed from leg results. That avoids the cash-out-as-win trap |
| `CLA-645_scripts/e645.jsonl` (tracker) | 361 NHL NO points-ceiling legs, screen mid 85–90c, both quotes tight, pre-tip | S751-N1 walk-forward |

**Twin leg definitions.**
- `pct(v, q)` is the sorted prior values at index ⌊q·n⌋.
- Each player's prior window holds at most 16 games for NFL and 20 for NHL.

| Code | Leg analog | Eligible (prior info only) | Miss when |
|---|---|---|---|
| QBF | QB YES passing-yards floor (`*PROT`-style) | Previous game ≥ 15 attempts for the same team; ≥ 6 prior games with ≥ 15 attempts | yards < pct(prior, 0.15) |
| QBC | QB NO passing-yards ceiling | Same | yards > pct(prior, 0.85) |
| RBF | RB YES rushing floor | Prior mean carries ≥ 10; previous game ≥ 8 carries | yards < pct(prior, 0.15) |
| WRF / WRC | WR/TE YES floor / NO ceiling on receiving yards | Prior mean ≥ 40 yards; previous game ≥ 3 targets | < pct 0.15 / > pct 0.85 |
| PC2 / PC3 | NHL NO 2+ / NO 3+ points ceiling | Prior mean points ≥ 0.5 / ≥ 0.9 | points ≥ 2 / ≥ 3 |
| PF1 | NHL YES 1+ point floor | Prior mean points ≥ 0.9 | points = 0 |
| SF2 | NHL YES 2+ SOG floor | Prior mean SOG ≥ 3.0 | SOG < 2 |

## 4. Results

### 4.1 NFL box twin: U-NFL-SCRIPT passes its gate (`a1_nfl_twin_pairs.json`)

`S` = same team, same game. `O` = opposing teams, same game. `X` = adjacent-game placebo, same week. R = joint misses / expected; game-clustered SE in brackets.

| Class (S = same team) | Direction | Pairs | Games | Joint / expected | **R (SE)** | Placebo X R | R by season, 2020 → 2026 |
|---|---|---:|---:|---|---|---|---|
| **QBF × WRC** (QB YES floor + receiver NO ceiling) | opposite | 5,807 | 1,729 | 56 / 188.7 | **0.30 (0.04)** | 0.95 (0.05) | 0.48, 0.26, 0.30, 0.33, 0.32, 0.18, 0.23 |
| **QBC × WRF** (QB NO ceiling + receiver YES floor) | opposite | 5,807 | 1,729 | 73 / 186.3 | **0.39 (0.05)** | 0.97 (0.05) | 0.26, 0.46, 0.26, 0.34, 0.32, 0.50, 0.59 |
| QBF × WRF | same (both low) | 5,807 | 1,729 | 410 / 255.5 | **1.60 (0.09)** | 1.08 (0.05) | 1.49, 1.83, 1.40, 1.84, 1.66, 1.33, 1.76 |
| QBC × WRC | same (both high) | 5,807 | 1,729 | 330 / 139.7 | **2.36 (0.15)** | 1.11 (0.07) | 2.32, 2.03, 2.62, 2.18, 2.52, 2.50, 2.38 |
| RBF × WRC | opposite | 5,361 | 1,647 | 161 / 152.4 | 1.06 (0.10) | 0.97 (0.05) | 0.99, 1.00, 0.99, 0.66, 1.12, 1.41, 1.27 |
| RBF × WRF | same | 5,361 | 1,647 | 188 / 207.1 | 0.91 (0.08) | 0.99 (0.05) | 0.87–1.03 |
| QBF × RBF | same | 2,550 | 1,556 | 95 / 108.1 | 0.88 (0.09) | 0.98 (0.06) | 0.71–1.13 |
| QBC × RBF | opposite | 2,550 | 1,556 | 90 / 79.3 | 1.13 (0.12) | 0.96 (0.07) | 0.50–1.54 |
| WRC × WRC (two receivers) | same | 4,144 | 1,606 | 95 / 90.9 | 1.05 (0.12) | 1.06 (0.06) | 0.86–1.33 |
| WRF × WRF | same | 4,144 | 1,606 | 194 / 166.8 | 1.16 (0.09) | 1.06 (0.05) | 0.98–1.43 |
| WRC × WRF (two receivers) | opposite | 8,288 | 1,606 | 225 / 244.0 | 0.92 (0.07) | 0.97 (0.04) | 0.81–1.01 |
| *O:* QBC × QBF (opposing QBs) | opposite | 2,656 | 1,279 | 68 / 94.3 | **0.72 (0.09)** | 0.99 (0.06) | 0.42, 0.79, 0.50, 0.86, 0.86, 0.64, 0.78 |
| *O:* QBC × QBC | same | 1,328 | 1,279 | 53 / 35.5 | 1.49 (0.20) | 1.08 (0.11) | 0.70–2.11 |
| *O:* QBF × QBF | same | 1,328 | 1,279 | 79 / 64.2 | 1.23 (0.14) | 1.04 (0.08) | 0.99–1.48 |
| *O:* QBF × WRC (other team's receiver) | opposite | 5,618 | 1,682 | 152 / 182.4 | 0.83 (0.07) | 0.95 (0.05) | 0.66–1.18 |
| *O:* QBC × WRC | same | 5,618 | 1,682 | 177 / 135.1 | 1.31 (0.12) | 1.11 (0.07) | 0.75–1.80 |
| *O:* RBF × RBF | same | 1,211 | 1,001 | 29 / 44.9 | 0.65 (0.12) | 0.91 (0.08) | 0–1.11 |

All 45 cells are in the file.

**Reading.**
- **The pass-volume unit is real, large and stable.**
  - A QB's passing yards and his receivers' yards are one quantity split among the receivers.
  - Legs that need the QB low and a receiver high, or the reverse, almost never miss together: 0.30 and 0.39, in every season from 2020 to 2026.
  - The placebo sits at 0.95–0.97.
  - This is the **pre-registered CLA-751 test**: "twin R ≤ 0.6 (game-clustered, 2020–2025 seasons); kill at twin R ≥ 0.85". On 2020–2025 alone, the seasonal values are 0.18–0.48. **Pass.**
- **Same-direction QB × receiver pairs are the helpful mirror.**
  - Both low (1.60) and both high (2.36) miss together.
  - On an all-must-hit ticket, that **raises** P(all hit) above the mid product.
  - It is the NFL version of the NHL stack.
- **The run/pass "script" story does not hold.**
  - RB YES rushing floor × WR NO ceiling is 1.06, at the placebo.
  - The trailing-team script (fewer carries, more targets) is too weak to measure at these tails. Volume is shared within the passing game, not between rushing and passing.
  - **U-NFL-SCRIPT must be scoped to QB × receiver pairs.** CLA-751's definition ("any two same-team player legs in opposite directions") would also veto harmless RB × WR pairs. On the 2020–26 twin, that would have been 5,361 harmless pairs against 5,807 useful vetoes.
- **Two receivers on one team.** Opposite directions give 0.92 against a 0.97 placebo, so target competition is not measurable at the tails. No rule.
- **Cross-team.**
  - Opposing QBs are linked through game pace. Opposite directions give 0.72, below 1 in 7 of 7 seasons; same direction gives 1.23–1.49.
  - This corrects CLA-751's "NFL cross-team flips". The flip was in selected *mixed-position* cells on 5–43 games. The QB × QB channel is stable.
  - z ≈ 2.5 against the placebo is below the Holm bar, so it is logged as lead **S782-P1** (log only).

*Maya:*
- The twin's legs are quantile proxies, not Kalshi lines. Real rungs are round numbers and the hit rates differ (§4.6).
- R is a ratio of tail co-exceedances. It can depend on how far into the tail the legs sit. At 78–85% hit the twin is a little looser than our 90%+ legs, and R usually moves **further** from 1 deeper in the tail. So 0.30 is likely conservative for 90c legs, but this was not tested.
- The eligibility filter (previous game ≥ 15 attempts) keeps a few QBs who were benched in-game. A benched QB's YES floor misses while his receivers' NO ceilings mostly hit, which pushes R down.
  - Kalshi would grade that QB leg too, so it is a real effect. It is still worth bounding: a pass excluding QBs with under 15 current attempts would leak, so it was not run.
  - The seasonal stability argues against a one-off artefact.

### 4.2 NHL box twin: the stack is confirmed, and a new opposed pair appears (`b1_nhl_twin_pairs.json`)

| Class | Direction | Pairs | Games | Joint / expected | **R (SE)** | Placebo X R | Nov / Dec |
|---|---|---:|---:|---|---|---|---|
| **S: PC2 × PC2** (two NO 2+ ceilings, same team) | same | 15,404 | 373 | 604 / 402.4 | **1.50 (0.12)** | 0.97 (0.07) | 1.44 / 1.57 |
| S: PC2 × PC3 | same | 10,521 | 368 | 233 / 123.7 | 1.88 (0.22) | 0.92 (0.10) | 1.99 / 1.76 |
| S: PC3 × PC3 | same | 1,908 | 329 | 27 / 10.1 | 2.67 (0.60) | 0.67 (0.19) | 2.93 / 2.32 |
| **S: PC2 × PF1** (teammate YES 1+ point + NO 2+ ceiling) | opposite | 10,521 | 368 | 416 / 663.1 | **0.63 (0.05)** | 1.04 (0.04) | 0.68 / 0.57 |
| **S: PC3 × PF1** | opposite | 3,816 | 329 | 50 / 108.4 | **0.46 (0.09)** | 1.03 (0.10) | 0.47 / 0.45 |
| S: PF1 × PF1 (two YES 1+ point floors) | same | 1,908 | 329 | 368 / 290.5 | 1.27 (0.11) | 1.00 (0.06) | 1.21 / 1.35 |
| S: PC2 × SF2 (points ceiling × SOG floor) | opposite | 3,729 | 311 | 111 / 113.7 | 0.98 (0.15) | 1.01 (0.08) | 0.94 / 1.03 |
| S: PF1 × SF2 | same | 1,220 | 279 | 110 / 89.7 | 1.23 (0.18) | 0.90 (0.08) | 1.26 / 1.17 |
| O: PC2 × PC2 (opposing teams) | same | 16,274 | 355 | 343 / 424.4 | 0.81 (0.09) | 0.97 (0.07) | 0.86 / 0.75 |
| O: PC2 × PC3 | same | 10,899 | 351 | 84 / 128.4 | 0.65 (0.13) | 0.92 (0.10) | 0.67 / 0.64 |
| O: PC2 × PF1 | opposite | 10,899 | 351 | 673 / 688.0 | 0.98 (0.06) | 1.04 (0.04) | 0.98 / 0.98 |

**Reading.**
- **U-NHL-STACK holds on an unselected universe.**
  - Same-team NO points ceilings miss together at 1.50, and deeper rungs couple more (PC3 × PC3: 2.67).
  - Against the placebo the gap is 0.53 with a combined SE of about 0.14, so z ≈ 3.8.
  - That clears CLA-751's "R ≥ 1.5 with jackknife z ≥ 3 against the placebo" bar **in level**, but on an independent universe rather than forward dates. The tracker's 2.26 was likely inflated by its in-sample window.
- **New opposed pair: U-NHL-SCRIPT.**
  - A YES 1+ point floor and a teammate's NO points ceiling need the team's goals to be both many and few. They rarely miss together: 0.63, and 0.46 against a NO 3+.
  - Mechanically this is the NHL twin of U-NFL-SCRIPT: one goal credits up to three skaters.
  - It matters for `*PROT` YES points floors, the only YES player points legs we can place, when they sit next to a teammate's NO ceiling.
- **The SOG floor is independent of points legs** (0.98, 0.94 opposing, against a 1.01 placebo).
  - A `*PROT` YES SOG floor is a clean diversifier on an NHL ticket.
  - Conditional on the existing goalie and TOI vetting, it is the closest thing to an "independent booster" inside a game.
- **Opposing-team NO ceilings** sit at 0.81 (z ≈ 1.4 against the placebo), roughly independent and perhaps slightly opposed through score effects.
  - That settles CLA-751's open cell in favour of the tracker (0.72), not the placed tickets (1.5–1.6). §4.3 shows why the placed number was high.

### 4.3 Twin classes on placed tickets (`d2_placed_pairs_vs_twin.json`, `d3_placed_nhl_topgame.json`)

De-duplicated leg pairs (each distinct ticker-side pair counted once; CLA-746 copy-inflation control). Expected = q_a·q_b with per-sport k (NFL 1.20, NHL 0.92).

| Class (twin R) | Unique pairs | Games | Joint / expected (indep.) | Placed R | R without top 1 / top 3 games |
|---|---:|---:|---|---|---|
| NFL S QB × REC, opposite (0.30) | 57 | 2 | 0 / 1.7 | 0 | — |
| NFL S QB × REC, both YES (1.6) | 45 | 10 | 7 / 0.9 | 7.5 | — |
| NFL S QB × REC, both NO (2.36) | 35 | 2 | 0 / 0.8 | 0 | — |
| NFL S RB × REC (1.0) | 183 | 6 | 1 / 4.1 | 0.24 | — |
| NHL S NO × NO, PTS/GOAL/AST (1.5) | 1,352 | 44 | 25 / 13.7 | 1.82 | **1.49 / 1.03** |
| NHL O NO × NO (0.84) | 1,435 | 42 | 30 / 14.3 | 2.11 | **1.36 / 0.83** |

**Reading.**
- **The NFL placed sample is too small to test anything** (2–10 games per cell). The signs agree with the twin except RB × REC, and that cell rests on 1 joint miss.
- **NHL.**
  - One game, **NYR–DET on Dec 11**, produced 12 opposing-team and 6 same-team joint misses against about 1.1 and 1.0 expected.
  - Remove it and same-team falls to 1.49, which matches the twin's 1.50. Opposing falls to 1.36, and to 0.83 without the top 3 games, which matches the twin's 0.81.
  - The placed "opposing-team coupling" is therefore **game concentration**: many NO ceilings across both sides of one game that went over. It is not a structural opposing-team channel.
  - The relevant control is the existing **T-GAME cap (≤ 3 legs per game)**. Those tickets carried more than 3 legs in that game.

### 4.4 Ticket-level walk-forward of `coupling_factor` (`d1_ticket_rows.json`, `d1_ticket_walkforward_summary.json`)

Inputs and models:
- 252 placed tickets, Dec 1–26, with every leg graded hit, miss or void (void legs dropped). Median 35 legs.
- `p_ind` = Π(1 − k·q). `p_twin` = p_ind · exp(Σ (R − 1)·q_a·q_b), using **only the twin R values from §4.1–4.2**. Those were fitted on box scores, so they are out-of-sample for every ticket.
- `p_full` adds CLA-751's NBA same-player rates (3.0 / 0.5).

| Window | Tickets | Wins | Σ p_ind | Σ p_twin | Σ p_full |
|---|---:|---:|---:|---:|---:|
| Dec 1–9 | 78 | 1 | 3.57 | 3.58 | 3.61 |
| Dec 10–26 | 174 | 1 | 3.99 | 4.01 | 4.09 |
| **All** | **252** | **2** | **7.56** | **7.60** | **7.70** |

| Metric (all) | Independence | Twin coupling | Twin + NBA |
|---|---:|---:|---:|
| Brier | **0.01027** | 0.01028 | 0.01032 |
| Log loss | **0.0391** | 0.0393 | 0.0397 |

| Factor bucket (twin) | Tickets | Wins | Σ p_ind | Σ p_twin | Median factor |
|---|---:|---:|---:|---:|---:|
| < 0.97 | 6 | 0 | 0.03 | 0.03 | 0.938 |
| 0.97–1.03 | 164 | 2 | 7.10 | 7.11 | 1.000 |
| > 1.03 | 82 | 0 | 0.43 | 0.46 | 1.072 |

**Reading.**
- The coupling term moves the expected win count by 0.04–0.14 when the actual shortfall is 7.56 − 2 = 5.56.
- Ticket failure is a **level and count** problem (CLA-734/742), not a correlation problem.
- With 2 wins, no ticket-level metric can separate the models. Brier is flat to the 5th decimal, and log loss is very slightly worse with coupling.
- **Verdict: reject `coupling_factor` as a probability adjustment.** It does not change the hit probability we act on.
- Keep it as an **audit field**. The pair-level rules (vetoes) are justified at the pair level (§4.1–4.2), where samples are large, not by ticket outcomes.

### 4.5 S751-N1 walk-forward (`c1_s751n1_walkforward.json`)

NHL NO points ceilings, screen mid 85–90c, both quotes tight, pre-tip. r = hit − placement mid, in pp.

| Week | Fell: legs, hit, r | Flat: legs, r | Rose: legs, r | Fell − rose |
|---|---|---|---|---|
| W1 Dec 3–7 | 32, 100%, **+14.2** | 18, −3.9 | 33, −15.4 | +29.6 |
| W2 Dec 8–14 | 58, 93.1%, **+7.2** | 27, +8.6 | 55, +2.4 | +4.8 |
| W3 Dec 15–21 | 41, 95.1%, **+8.5** | 36, −12.9 | 18, −4.6 | +13.1 |
| W4 Dec 22–26 | 8, 100%, **+13.6** | 2, +13.0 | 6, −5.1 | +18.7 |

**Expanding per-date split.** Fallers on dates before D are training; fallers on D are the test. That gives 11 test dates from Dec 6, and the test r is positive on 10. The exception is Dec 10: 9 legs at −19.7. The training r never drops below +8.2.

**Brier of m_screen against m_place on fallers:** m_screen is better on 13 of 14 dates. *Maya:* this criterion is close to automatic. For fallers m_screen > m_place, so whenever a faller hits, m_screen scores better. It adds nothing beyond r > 0 and is replaced in §9 by a log-loss test with a calibration-slope check.

**Reading.**
- The faller effect is **stable across all four weeks**. Risers are negative in 3 of 4 weeks, and "flat" is noise (−12.9 to +13.0).
- Every one of these dates fed the discovery, so this is internal stability, not out-of-sample confirmation.
- **S751-N1 stays a shadow lead.** The forward rule in §9 is unchanged except for the Brier criterion.

### 4.6 Twin leg calibration by bucket (`b2_nhl_twin_ceiling_calibration.json`; NFL from the `nfl_twin_legs` summary)

**NHL NO points ceilings.** p = Poisson(prior mean points) of staying under the rung:

| Leg | Predicted bucket | Legs | Games | Predicted | Hit | Brier | Nov / Dec hit (vs pred) |
|---|---|---:|---:|---:|---:|---:|---|
| NO 2+ | 80–85 | 984 | 338 | 82.7 | 84.9 | 0.129 | 84.9 / 84.8 (82.6 / 82.7) |
| NO 2+ | **85–90** | 1,295 | 364 | 87.8 | **89.0** | 0.098 | 87.3 / 90.7 |
| NO 2+ | **90–95** | 618 | 281 | 90.9 | **92.2** | 0.072 | 91.4 / 92.9 |
| NO 3+ | 85–90 | 501 | 284 | 87.7 | 91.4 | 0.080 | 91.6 / 91.1 |
| NO 3+ | **90–95** | 869 | 336 | 92.1 | **93.9** | 0.058 | 94.3 / 93.6 |

**NFL quantile legs** (nominal hit ≈ 85% for floors and about 85–88% for ceilings):

| Leg | Legs | Hit | By season (range) |
|---|---:|---:|---|
| QB YES floor | 3,104 | 78.1 | 76.8–80.7 |
| RB YES floor | 2,955 | 80.7 | 78.9–82.2 |
| WR YES floor | 6,622 | 80.0 | 78.0–82.5 |
| QB NO ceiling | 3,104 | 83.8 | 80.0–86.1 |
| WR NO ceiling | 6,622 | 85.2 | 83.5–86.9 |

**Reading.**
- A player's own recent distribution **overstates YES floors by 5–7 pp** in the NFL. Recent-form quantiles regress, and the floor rung is the first to fail (compare CLA-105, "floors fail late").
- NHL Poisson NO ceilings **understate** the hit rate by 1–4 pp, more at NO 3+. Points are under-dispersed against Poisson at the high end.
- Neither is a selector: the twin has no prices, and CLA-102/284 found that box models lose to the mid.
- The practical rule is unchanged. Never price a `*PROT` floor from box quantiles; the tight placement mid is `p_leg`. Box models are only good for the **pair structure** (R), which the mid does not contain.

## 5. Cross-sport transfer table (updated)

| Sport | Unit × direction rule | Evidence now | Next test |
|---|---|---|---|
| **NFL** | **U-NFL-SCRIPT v2**: same-team QB pass leg × receiver leg, opposite directions → veto. Same-direction QB × receiver pairs allowed (1.6–2.4x). RB × WR exempt | Twin 0.30 / 0.39 across 7 seasons; placed 0 / 1.7 | Forward: count vetoes on Week 17–18 and playoff drafts (log only) |
| **NHL** | **U-NHL-SCRIPT**: same-team YES points floor × NO points ceiling → veto. U-NHL-STACK: log only. SOG floors are independent | Twin 0.63 / 0.46; stack 1.50; SOG 0.98 | Forward twin on unsealed box scores; placed counts |
| NBA | CLA-718/751 T-ENTITY / T-OPP unchanged. Twin not built: NBA boxes are present (`data/raw/nba_box`) but out of time this pass | CLA-751 3.0 / 0.46 (contracts, both windows) | Same twin design: points × rebounds × assists for one player, and teammates' usage split (the passing-game analog: two high-usage teammates' points legs in opposite directions) |
| NCAAB* | U-MARGIN (logic) | CLA-751 | Research only |
| NCAAF | Expect NFL-like QB × receiver opposition | No twin data on disk in a CSV form found this pass | Build the twin when a college player-game CSV is available. Log only |
| MLB | Pitcher K YES floor × opposing batter NO total-bases ceiling (same unit: the pitcher's dominance, same miss direction) → stack. Pitcher K YES × opposing batter YES hits → opposed | Offseason | Pre-register before Opening Day; twin from a Statcast game log |

\*Research only; never on live tickets.

## 6. Rules (shadow spec; evaluated after CLA-645 R0–R7, CLA-653 G1–G7, CLA-689 §6, CLA-718 §6 and CLA-751 §6)

No rule changes `p_leg = m_place`.

| Id | Sport | Condition | Action | Status |
|---|---|---|---|---|
| **U-NFL-SCRIPT v2** | NFL (NCAAF by analogy, log only) | Same team; one leg in {PASSYDS, PASSCOMP, PASSTDS} and one in {REC, RECYDS}; `dir_a ≠ dir_b` | Veto the pair. Keep the higher-mid leg. Refill from another game, or with a same-direction leg in this game, at mid ≥ the floor and at the same or a safer rung | **Gate passed; awaiting Blaine's yes** |
| U-NFL-SCRIPT (v1 scope) | NFL | RB × receiver, opposite directions | **No veto** (twin 1.06) | v1 scope retired |
| **U-NHL-SCRIPT** | NHL | Same team; a YES {PTS, GOAL, AST} leg (any `*PROT` YES points/goals/assists floor) and a NO {PTS, GOAL, AST} leg on a different skater | Veto the pair; keep the higher-mid leg; refill from another game | **New; shadow; Blaine's review** |
| U-NHL-STACK | NHL | Same-team NO ceilings | Log the count; no veto; T-GAME still binds | Confirmed (twin 1.50). Log only |
| T-GAME | All | More than 3 legs in one game | Drop the lowest-mid excess leg; refill elsewhere | Standing; §4.3 shows its value |
| S782-P1 | NFL | Opposing QBs' pass legs in opposite directions | Log | New lead, log only |
| S751-N1 | NHL | As in CLA-751 | Log `p_shadow = m_screen` | Shadow |
| T-AUDIT | All | Every ticket | Log `mid_product`, `coupling_factor_twin`, `pair_classes`, `vetoes` | `coupling_factor` is audit only |

**Dabble 16.**
- Apply U-NFL-SCRIPT v2, U-NHL-SCRIPT, T-ENTITY, T-OPP and T-GAME. Replace every vetoed leg so the slip stays at exactly 16.
- On NHL slates, finalise after the 2:30 PM PT goalie and injury report.
- No NCAAB.
- The cost of one surviving opposed pair at q ≈ 0.10–0.12 is about −1.0 pp of joint hit (−0.7 × 0.0144), so a 16-leg slip with 3 such pairs loses about 3% relative.

**Worked examples (research only; stakes as Blaine requests, in dollars).**
1. **NFL.** A draft holds a KC QB YES 225+ passing yards (`*PROT`) and a KC WR NO 80+ receiving yards.
   - U-NFL-SCRIPT v2 vetoes the pair. Keep the higher-mid leg.
   - If the `*PROT` QB floor stays, refill with a KC WR **YES** receiving floor (same direction, a 1.6x stack) or with a leg from another game.
   - A KC RB YES rushing floor next to the WR NO ceiling is allowed.
2. **NFL dollars.** On a $2.50 ticket at 20x ($50 payout) with mid product 0.050, three opposed QB × WR pairs at q = 0.12 give a factor of exp(3 × −0.7 × 0.0144) = 0.970.
   - The hit probability drops to 0.0485, worth about **$0.075 of expected value per ticket**.
   - Small per ticket, but free to avoid.
3. **NHL.** A `*PROT` YES 1+ point on a COL star (ask 0.97), plus a NO 2+ points ceiling on his linemate (mid 0.90).
   - U-NHL-SCRIPT vetoes the pair. Keep the `*PROT` floor; it passes R5.
   - Take the NO ceiling from another game. If that player's safer rung is at its exposure cap, switch to a different player, not to a tighter rung.
4. **NHL SOG filler.** A `*PROT` YES 2+ SOG floor in a game that already holds two NO points ceilings is pair-neutral (0.98). It is allowed up to the T-GAME cap.

## 7. Prototype (unexecuted; standard library only)

```python
# cla782_unit_lint_v2.py — research prototype, never executed (python3 not allowed in this runner)
import json, math, sys

QB = {"KXNFLPASSYDS", "KXNFLPASSCOMP", "KXNFLPASSTDS"}
REC = {"KXNFLREC", "KXNFLRECYDS"}
NHL_PTS = {"KXNHLPTS", "KXNHLGOAL", "KXNHLAST"}

# Twin R table (CLA-782 sections 4.1-4.2); keys: (sport, class)
R = {("nfl", "qb_rec_opp"): 0.30, ("nfl", "qb_rec_yesyes"): 1.60, ("nfl", "qb_rec_nono"): 2.36,
     ("nhl", "same_opp"): 0.63, ("nhl", "same_nono"): 1.50, ("nhl", "same_yesyes"): 1.27,
     ("nhl", "opp_nono"): 0.84}
VETO = {("nfl", "qb_rec_opp"), ("nhl", "same_opp")}

def series(t):  return t.split("-")[0].replace("PROT", "")
def gtok(t):    return t.split("-")[1]
def ent(t):     return t.split("-")[2]

def team(entity, game_token):            # CLA-751 tm(): try 3, 2, then 4 letters against the matchup
    m = game_token[7:]
    for L in (3, 2, 4):
        if len(entity) > L and (entity[:L] == m[:L] or entity[:L] == m[-L:]):
            return entity[:L]
    return None

def pair_class(a, b):
    if a["sport"] != b["sport"] or gtok(a["ticker"]) != gtok(b["ticker"]) or ent(a["ticker"]) == ent(b["ticker"]):
        return None
    sa, sb = series(a["ticker"]), series(b["ticker"])
    ta, tb = team(ent(a["ticker"]), gtok(a["ticker"])), team(ent(b["ticker"]), gtok(b["ticker"]))
    if ta is None or tb is None:
        return None
    same, opp_dir = ta == tb, a["side"] != b["side"]
    if a["sport"] == "nfl" and same and {sa in QB, sb in QB} == {True, False} and (sa in REC or sb in REC):
        return "qb_rec_opp" if opp_dir else ("qb_rec_yesyes" if a["side"] == "yes" else "qb_rec_nono")
    if a["sport"] == "nhl" and sa in NHL_PTS and sb in NHL_PTS:
        if same:
            return "same_opp" if opp_dir else ("same_nono" if a["side"] == "no" else "same_yesyes")
        if a["side"] == b["side"] == "no":
            return "opp_nono"
    return None

def lint(ticket_legs, k={"nfl": 1.20, "nhl": 0.92, "nba": 1.03}):
    classes, vetoes, lf = {}, [], 0.0
    for i in range(len(ticket_legs)):
        for j in range(i + 1, len(ticket_legs)):
            a, b = ticket_legs[i], ticket_legs[j]
            c = pair_class(a, b)
            if c is None:
                continue
            classes[c] = classes.get(c, 0) + 1
            qa = (1 - a["ask"]) * k.get(a["sport"], 1); qb = (1 - b["ask"]) * k.get(b["sport"], 1)
            lf += (R[(a["sport"], c)] - 1) * qa * qb
            if (a["sport"], c) in VETO:
                vetoes.append([a["ticker"] + ":" + a["side"], b["ticker"] + ":" + b["side"], c])
    mid_product = math.prod(m["mid"] for m in ticket_legs)
    return {"schema": "cla782.unit_lint.v2", "pair_classes": classes, "vetoes": vetoes,
            "mid_product": mid_product, "coupling_factor_twin": math.exp(lf),
            "action": "log_only", "shadow_stake_usd": 0.0}

if __name__ == "__main__":
    for line in sys.stdin:
        t = json.loads(line)
        print(json.dumps({"ticket": t.get("ticket"), "label": t.get("label"), **lint(t["legs"])}))
```

First check once `python3` is allowed: re-run it on `legs_all.jsonl` tickets and match `d2_placed_pairs_vs_twin.json` class counts (before de-duplication) and `d1_ticket_rows.json` `lt`.

## 8. Shadow output schema

**Ticket rows `cla782.unit_lint.v2`** (proposed path `research/live_tracker/shadow/cla782_unit_lint_<date>.jsonl`; nothing has been written there):

| Field | Type | Meaning |
|---|---|---|
| `ticket`, `label`, `rung`, `slate_date` | str | Identity |
| `n_legs` | int | Legs after void removal |
| `pair_classes` | dict | Counts by `qb_rec_opp`, `qb_rec_yesyes`, `qb_rec_nono`, `same_opp`, `same_nono`, `same_yesyes`, `opp_nono`, plus CLA-751's `T_ENTITY` / `T_OPP` |
| `vetoes` | [[leg, leg, class]] | U-NFL-SCRIPT v2, U-NHL-SCRIPT, T-OPP, U-MARGIN |
| `max_legs_per_game` | int | For T-GAME |
| `mid_product` | num | Π m_place |
| `coupling_factor_twin` | num | exp(Σ (R − 1)·q_a·q_b), twin R only. Audit, not a probability |
| `twin_R_version` | str | `"cla782-2026-12-28"` |
| `n_s751`, `n_s782_p1` | int | Lead flags |
| `stake_usd` | num | Blaine's requested stake |
| `action`, `shadow_stake_usd` | str, num | `"log_only"`, `0.0` |
| `won` | bool | Filled at grading from leg results, never from the cash-out field |

## 9. Promotion criteria, kill rules and multiple-testing ledger

**Ledger.** This pass logged 129 cells: 45 NFL twin classes, 30 NHL twin classes, 8 calibration buckets, 5 NFL calibration rows, 3 ticket models, 8 placed classes, 2 top-game cells, 16 S751-N1 cells (12 week × class, plus 4 weekly fell − rose contrasts), 11 expanding dates, and 1 replaced run (the first ticket program failed to compile). They are in `CLA-782_scripts/multiple_testing_ledger.jsonl`. The topic's running count is **694 + 129 = 823**, so the two-sided Holm bar is about **z 4.0**.

| Lead / rule | Evidence | z against placebo | Promotion | Kill |
|---|---|---|---|---|
| **U-NFL-SCRIPT v2** | Twin 0.30 (7 of 7 seasons), mirror 0.39; pre-registered gate R ≤ 0.6 | ≈ 10 | **Gate met.** Process rule (removes pairs, adds no legs): needs only Blaine's yes. Suggested first step: log-only on Week 17–18 drafts with a veto count | Forward twin season R ≥ 0.85 |
| **U-NHL-SCRIPT** | Twin 0.63 (both months), 0.46 at NO 3+ | ≈ 6.4 | Sign predicted by CLA-751's model; clears Holm. Needs a forward box-score month (Jan 2027, unsealed only with Blaine) with R ≤ 0.8, then Blaine's yes | Forward R ≥ 0.9 |
| U-NHL-STACK (log) | Twin 1.50; tracker 2.26; placed 1.49 without one game | ≈ 3.8 | Stays log only. A preference rule would also need the CLA-670 multiplicative-pricing check | Forward twin R < 1.2 |
| `coupling_factor` as a probability | No ticket Brier or log-loss gain (2 wins) | — | **Rejected** as an adjustment; kept as an audit field | — |
| S751-N1 | +7.2 to +14.2 pp in 4 of 4 weeks; 10 of 11 expanding dates | in sample | Forward t ≥ 3.0 on unsealed dates (about 40 legs). **Replace** the Brier-on-60%-of-dates criterion with: forward log loss of m_screen below m_place, **and** a calibration slope of y on m_screen within [0.7, 1.3] | 40 forward legs with r < +3 pp |
| S782-P1 (NFL pace) | 0.72, 7 of 7 seasons | ≈ 2.5 | Log only; needs z ≥ 4 or a pre-registered forward season | Forward R ≥ 0.95 |

**Maya's six gates.**

| Gate | Result |
|---|---|
| Fees | No price-EV claim. R is a probability ratio; the dollar figures are mid-based sensitivity |
| Leakage | Thresholds and eligibility use prior games only; expected values use the fold's own marginal rate (a level-only normaliser); Dec 27+ sealed |
| Sample size | NFL twin 1,729 games; NHL twin 373 games. Placed NFL pairs (2–10 games) and ticket wins (2) are explicitly called untestable |
| Proxy price | The twins have no prices; they are used only for pair structure, never for leg probability (§4.6) |
| Multiple testing | 129 cells logged. The two veto rules clear z 4.0; U-NFL-SCRIPT was pre-registered |
| Holdout | Untouched: Dec 27+ games and NFL 2026 week 16+. Forward tests listed above |

*Maya (adversarial).*
- Both veto rules are **structural** (shared volume), visible before the game, and they only remove pairs. That is the safest class of rule this project has produced.
- The risk is not a false positive on the effect. It is **refill quality**. If vetoing a pair forces a lower-mid leg onto the ticket, the marginal loss can exceed the coupling gain:
  - Coupling gain ≈ 0.7·q_a·q_b ≈ 1 pp.
  - Replacing a 0.93 leg with a 0.91 leg costs 2 pp.
- **The refill must be at an equal or higher mid, or the veto should keep the pair.** Add this as a precondition: veto only when a replacement with `m_place ≥ min(m_a, m_b) − 0.005` exists.

## 10. Sora — exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file)

- **Volume-split units are the real parlay factors.** NFL passing yards are split across receivers, and NHL goals are credited to up to three skaters. The NBA analog is usage: two teammates' points split one team total.
  - Hypothesis: same-team NBA points legs in opposite directions (A YES floor + B NO ceiling) are opposed at about 0.6, and same-direction pairs are stacked.
  - CLA-751 found no coupling between NBA teammates on the tracker, but it pooled all stats. A points-only twin from `data/raw/nba_box` would separate them. Send to Maya.
- **SOG floors are the hidden independent booster.** They are uncorrelated with points legs within the game, so a `*PROT` SOG floor adds hit probability without adding correlated risk.
  - Test: are `*PROT` SOG floors at 96c+ calibrated to the mid on the tracker? If so, they are the best NHL ticket filler.
- **Dead end:** the NFL run/pass game-script channel (RB floor × WR ceiling). It is not visible at the tails in 7 seasons; drop it from future briefs.

## 11. Limits and traps

- The **twins are proxies**: quantile or Poisson thresholds, not Kalshi rungs, and their hit levels (78–94%) are a little looser than our 90%+ legs.
- NFL eligibility conditions on appearing in the box score. A DNP is excluded, which matches Kalshi's void.
- The NHL twin covers 2026-27 only (Oct 16 to Dec 26). That is the same period as the tracker, but a different, unselected universe.
- Team parsing on placed tickets uses CLA-751's `tm()` with a 3, 2, 4 letter order. The rare TB/TOR-style misassignment remains.
- Ticket wins were recomputed from leg results. 252 of the Dec 1–26 tickets had every leg final.
- The second-order factor overstates tails when Σ|log| > 0.1. That is irrelevant here, since it is now audit only.
- The NBA box twin was not run; the time box ran out.

## 12. Reproduction

All programs are in `research/claude_architect/reports/CLA-782_scripts/README.md`. Outputs beside it:
- `nfl_twin_legs.jsonl`, `a1_nfl_twin_pairs.json`
- `nhl_twin_legs.jsonl`, `b1_nhl_twin_pairs.json`, `b2_nhl_twin_ceiling_calibration.json`
- `c1_s751n1_walkforward.json`
- `d1_ticket_rows.json`, `d1_ticket_walkforward_summary.json`, `d2_placed_pairs_vs_twin.json`, `d3_placed_nhl_topgame.json`
- `multiple_testing_ledger.jsonl`

===== END PRIOR REPORT research/claude_architect/reports/cla-782_walk_forward_validation_follow_through_on_report_cla_751_cro.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
