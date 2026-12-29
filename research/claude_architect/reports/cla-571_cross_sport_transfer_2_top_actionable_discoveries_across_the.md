# CLA-571 — Cross-sport transfer: "2. Top actionable discoveries across the harvest"

Claude Architect, worker 4. Written December 28, 2026, 02:05–03:05 AM PT. Research, spec and prototype only. No bets, RFQs, SQLite databases, production edits, daemon restarts, commits or pushes. Every game row used is dated December 26, 2026 or earlier; the December 27+ holdout stays sealed. Scope is the six core sports only: NBA, NFL, NHL, NCAAB, NCAAF and MLB.

Scripts, extracts and golden values: `research/claude_architect/reports/CLA-571_scripts/README.md`. `python3` and `jq -f` were refused in this runner, so every number came from inline `jq`. The Python prototype (`cla571_xsport_guard.py`) has never been executed.

## 0. Bottom line

**What the topic is.** The topic is the heading of `research/discovery/reddit_alpha/catalog.md:56-96`. It is a 35-row index of Reddit, GitHub and paper ideas, not one hypothesis. Four earlier briefs worked on the same table:

- CLA-200 scored every row (walk-forward);
- CLA-290 built a prototype from them;
- CLA-388 turned them into leg rules;
- CLA-479 ran the post-mortem.

About 50 cross-sport briefs (CLA-499 to CLA-563) have since tested most of the individual ideas sport by sport. This brief does three things:

1. It maps the 26 in-scope rows onto 10 transferable ideas, with each sport's analog, data, expected effect on leg hit probability, test plan and current status (§2, §3).
2. It runs the two transfers that were still open (§4, §5).
3. It specifies what can be built from them (§7).

**Results**

1. **Overtime channel (catalog row 30, "OT total tails"), all six sports, 18,361 games.** Overtime is a large share of the over-tail only where it adds a large chunk of the total compared with the sport's σ:
   - **NCAAB:** 26 of 58 games that went 2σ over the close went to OT (44.8%). P(2σ over | OT) is 22.0% against 1.5% in regulation-only games. P(OT) falls from 9.5% at spreads of 3 or less to 1.2% at spreads above 14. That OT gradient alone predicts a 1.7 pp difference in 2σ-over risk between close and lopsided games; the measured difference is 1.5 pp (3.16% against 1.66%).
   - **NFL, MLB, NCAAF:** OT is 4–13% of over-tails, and the spread or moneyline moves P(OT) by at most 2.8 pp. The pre-game OT effect on a tail leg is at most 0.07 pp. **Closed.**
   - **NBA:** P(OT) 4.4%, and close spreads do not raise it (1 OT in 86 games at spread ≤ 3; CLA-085). **Closed.**
   - **NHL:** the effect is parity, not spread. An OT or shootout game always ends on an odd total. On 4,535 games, **0 of 336 Over-9.5 busts were OT-caused**, against 142 of 800 Over-8.5 busts (17.8%) and 51 of 219 Over-10.5 busts (23.3%). This replicates CLA-084. The live booster already fails closed below the 9.5 rung (`tail_total_boosters.py:35`, `NHL_MIN_RUNG = 10`). The extra 2.6 pp that 10.5 buys over 9.5 is worth at most about 2c more ask.
2. **Team over/under lean against the closing total (row 29, "how much one game tells us"), 5 sports, 10,141 eligible games, chronological splits.** The lean is the shrunk as-of mean of each side's residual (final − close) over earlier games; MLB uses the two starting pitchers.
   - The lean does **not** carry. Pass-through slopes of the next residual on the lean (test period):
     - NFL −0.19 (SE 0.10);
     - NBA −0.43 (0.38);
     - NCAAB +0.16 (0.13);
     - MLB pitchers −0.06 (0.13).
   - Walk-forward tail models beat the pooled base rate nowhere. ΔBrier ranges from −1.0 to +4.6 ×10⁻⁴, with |z| ≤ 1.7 for every usable sport.
   - NFL shows mild **reversion**: teams that have been running over are *more* likely to land 1.5σ under (6.4% against 3.9%, tertile z ≈ 2.0). Its walk-forward Brier gain is not significant (z −0.97). It is logged as shadow lead S571-1.
   - NCAAF has a +0.96 slope (SE 0.43) on 92 games with a 16-game train split. That is underpowered, of opposite sign to NFL, and goes to next-season replication only.
   - **Closed.** Team O/U records are display-only in every sport, extending CLA-392's NFL ATS result to totals.
3. **Nothing in the harvest changes a live leg.** The cross-sport matrix (§3) closes or leaves in shadow every in-scope idea. In each case the trait persists but the leg is priced, or the trait is noise. What transfers to all six sports is **method**:
   - the tight two-sided mid is the leg probability;
   - every feature carries an as-of timestamp;
   - cells picked from a back-test are never trusted forward;
   - candidates are graded on Brier or log loss, not ROI.

**Multiple-testing ledger:** 27 new looks (21 of them testing a rule), 0 promotions (§9). New shadow items: S571-1 (NFL under-tail reversion tag) and the `ot_tag` audit field (§7). Both are shadow-only and need Blaine's sign-off and a forward t ≥ 3.0 before any live use.

## 1. Scope, inputs and safety

**Scope rules**

- **Sports.** Core six only. Catalog rows on soccer (5–8), tennis (32), Bitcoin options (17) and generic prediction-market papers (13, 14) are used only for their method, applied to our own six sports.
- **NCAAB** is scored for research. It is never eligible for a live ticket: the standing CBB exclusion, and the default NCAAB exclusion in `fast_parlay_placer.py` and `prewarm_pool.py`.
- **MLB** is out of season (Opening Day 2027-03-24). MLB rows are tested on 2023–2025 history only.

**Inputs.** All are read-only extracts from earlier briefs; no database was opened.

| File | Sport | Rows | Dates | Used for |
|---|---|---:|---|---|
| `CLA-086_scripts/nfl_feat.jsonl` | NFL | 4,591 | 2010 – Dec 25 2026 | Close total and spread, final, OT (§4, §5) |
| `CLA-085_scripts/nba_feat.jsonl` | NBA | 344 | Oct 20 – Dec 25 2026 | Close total and spread, final, regulation total, OT |
| `CLA-044_scripts/analysis_2027.jsonl` | NCAAB | 2,233 | Nov 1 – Dec 23 2026 | DraftKings close, final, OT |
| `CLA-062_scripts/gx.jsonl` | NCAAF | 311 | Oct 27 – Dec 26 2026 | Close total and spread, linescores (OT if more than 4 periods) |
| `CLA-086_scripts/mlb_feat.jsonl` | MLB | 6,347 | 2023 – Aug 2025 | Close total, final, innings, starting pitchers, home moneyline probability |
| `CLA-084_scripts/g_hist.jsonl` + `g_2026.jsonl` | NHL | 4,535 | 2023-24 – Dec 22 2026 | Exact finals with OT and shootout flags (no closing lines on disk) |
| Cited outputs: CLA-085, 084, 200, 388, 479, 529, 545, 550, 555, 563 and the cross-sport sub-index | — | — | — | Statuses in §3 |

**Leakage controls**

- Every lean uses strictly earlier dates in the same season. Same-date games of the same side never see each other.
- Train and test splits are chronological.
- σ thresholds in §5 come from the train split.
- The σ values in §4 are fixed constants from CLA-550. §4 is descriptive (no rule is fitted there), so this does not leak into any test.

## 2. Decomposing the 35 rows

| Idea | Catalog rows | Core-6 analog | Leg type it would touch |
|---|---|---|---|
| I1 Official skill / tendency | 1, 2, 3 | Umpire zone (MLB), crew chief (NBA), crew PP rate (NHL), crew penalties (NFL/NCAAF), whistle (NCAAB) | Totals tails, K/BB floors, foul-driven floors |
| I2 Leakage audit / consensus / pre-logged grading | 4, 7, 10 | As-of lint on every leg probability; grade only pre-start logs | All legs (audit) |
| I3 Market baseline + calibration layer | 5, 8, 11–14 | Kalshi tight mid as leg p; isotonic / offset layers | All legs |
| I4 Favourite–longshot / maker–taker | 15 | 85–99c YES and NO legs, taker at ask | All high-probability legs |
| I5 Line moves / CLV | 6, 34 | Steam before placement, CLV after | All legs (audit) |
| I6 Cross-venue fair price / devig | 16, 33 | Book no-vig vs Kalshi mid | Props, lines |
| I7 Rolling windows / shrinkage / "one game tells little" | 9, 29 | Volume vs rate half-lives; positional defence; team ATS/O-U form | Player floors, totals |
| I8 Pitcher suppression, deception, fatigue, bullpen | 18–23 | MLB direct; NHL goalie fatigue/backup; NBA/NFL starter removal | K floors, totals, starter floors |
| I9 Simulation calibrated to league rates, OT rules | 25, 30 | Game-script sims; OT/extra-period tails | Tail totals, spreads |
| I10 Player impact / creation metrics | 26, 27, 28 | Self-creation share, RAPM-style impact | Points/assists floors and ceilings |
| — Data tooling | 24, 31, 35 | — | None (not leg-level) |

## 3. Cross-sport transfer matrix

Expected effect is on true leg hit probability **against the Kalshi mid** (or the closing line where there is no Kalshi leg). "Priced" means the trait is real and persists, but the market already has it.

### 3.1 NBA (live; props must be `*PROT` YES or NO; tail totals)

| Idea | NBA analog | Data on disk | Expected effect on leg hit | Status / test plan |
|---|---|---|---|---|
| I1 | Crew chief O/U tendency (+10.9 / −10.0 in the thread) | 4,004 games with officials (CLA-200) | 0 | **Closed.** YoY r −0.24; extremes are chance (CLA-200). Composition r 0.05 (CLA-541) |
| I2 | As-of check on `cal_p` vs mid | `legs_shadow.jsonl` | 0 on accuracy; prevents stale-price legs | Audit lint (CLA-479 §7). MODEL_DISAGREE shadow (CLA-388 N2) |
| I3 | Mid as leg p; isotonic layer | 9,662 tight legs | 0. Isotonic layers tie or lose (on NBA `cal_p` +0.06 ×10⁻⁴ Brier; on the pooled mid +0.47) | **Holds** (CLA-388 N1, CLA-545) |
| I4 | Taker at ask, 85–98c | Tracked and placed legs | Hit − ask −0.8 pp at 90c+ (pooled tight quotes) | Priced (CLA-200); half-spread is the cost (CLA-479) |
| I5 | Steam, CLV | Tracked quotes | 0; CLV is an anti-signal | **Closed** (CLA-113, CLA-479) |
| I6 | Book prop no-vig | Book prop join | Book loses to mid | **Closed** (CLA-284) |
| I7 | Rolling 10–20 game windows; positional defence; team O/U lean | `nba_dvp.jsonl`; this brief §5 | 0 | **Closed.** Positional defence null (CLA-200); two clocks (CLA-561); lean slope −0.43 ± 0.38 (§5) |
| I8 | Starter removal / blowout minutes | CLA-524, 539 | 0 vs mid | **Closed** (quick-hook coach trait is noise) |
| I9 | OT and possession tail on totals | §4 | OT 4.4%, not predicted by spread | **Closed** (§4.2, CLA-085 N-V8) |
| I10 | Self-creation share | CLA-515/330 | 0 | **Closed.** Share stable, efficiency noise, priced |

### 3.2 NFL (live; `*PROT` YES props, lines, tail totals)

| Idea | NFL analog | Data | Expected effect | Status / test plan |
|---|---|---|---|---|
| I1 | Crew penalty rate / yards | Penalty extracts (CLA-518) | 0 | **Closed.** Not persistent (CLA-518, CLA-541 split-half −0.36) |
| I2 | Feature availability audit (row 4's leakage case) | — | Audit | Lint applies as-is |
| I3 | Mid as leg p | 137 tight standard placed legs | +0.5 pp vs mid (z 0.19) | **Holds**, thin (CLA-545) |
| I4 | Taker at ask; `*PROT` YES under 96c | Placed legs | `*PROT` YES tight −12.8 pp vs ask (n 30, z −1.5) | Sub-96c `*PROT` floor gap (CLA-559 z −3.0 with NBA) |
| I5 | Line move into kickoff | Book open/close | 0 | **Closed** (CLA-558) |
| I6 | Book vs Kalshi | CLA-195 | 0 | **Closed** |
| I7 | "How much one game tells us"; team O/U lean | 15,008 team-games (CLA-392); 3,774 games here | ATS: tails flat. O/U lean: **reverts** (slope −0.19 ± 0.10) | **Closed** as a credit. Under-tail reversion is S571-1 (shadow) |
| I8 | QB/RB removal; snap jumps | CLA-524, 532 | 0 vs mid | **Closed** |
| I9 | OT rules (the row 30 thread) | 4,591 games | OT 6.0%; at most 0.07 pp on a tail leg | **Closed** (§4.2) |
| I10 | Target/rush share | CLA-508, 514 | Volume persists; legs null | **Closed** |

### 3.3 NHL (live; no `*PROT` props, so NO ceilings and tail-total NO boosters)

| Idea | NHL analog | Data | Expected effect | Status / test plan |
|---|---|---|---|---|
| I1 | Crew minor-penalty / PP rate | `nhl_games_refs_asof.csv` | 0 on legs; booster veto noted | **Closed** (CLA-148/156/341/526) |
| I2 | As-of lint; MODEL_DISAGREE on points NO | Tracked legs | NO ceilings −8.4 pp when `cal_p` < mid − 1 (with NBA) | Shadow (CLA-388) |
| I3 | Mid as leg p | 1,591 tight legs | Points NO mid about 1.8 pp low | Shadow S544-2 / CLA-545; no forward t yet |
| I4 | Taker at ask | Placed | At ask | Priced |
| I5 | Goalie-confirmation steam | CLA-110, 114 | Effect fading | **Closed** |
| I6 | Book total no-vig | DK close Dec 4–15 only | — | Data gap: no closing totals before Dec 4 2026 |
| I7 | Team O/U lean | No closing-total history | Untestable | **Data gap.** Plan: archive the ESPN/DK total each night; test after 400 lined games with the §5 program |
| I8 | Backup goalie / goalie fatigue | CLA-110 | Effect fading | Shadow only |
| I9 | OT / shootout on totals | 4,535 exact finals | **Parity:** OT busts 8.5 and 10.5 only | Holds; already live via `NHL_MIN_RUNG = 10` (§4.3) |
| I10 | Net-front / tip finisher | CLA-516, 515 | Points NO −3.4 vs mid (shadow) | Shadow |

### 3.4 NCAAB (research only; never on live tickets)

| Idea | NCAAB analog | Data | Expected effect | Status / test plan |
|---|---|---|---|---|
| I1 | Whistle rate | CLA-344, 527 | Split-half 0.40; tail-total lead z 2.4 | Research shadow only |
| I3 | Mid as leg p | 8,973 tight legs | Isotonic `cal_p` loses to mid by 26 ×10⁻⁴ Brier | Mid holds (CLA-388) |
| I4 | Tail-total NO at 85c+ | Tracked | Fails (CLA-544 placebo arm) | Research only |
| I7 | Team O/U lean | 1,614 games | Slope +0.16 ± 0.13; ΔBrier ±0.3 ×10⁻⁴ | **Closed** (§5) |
| I9 | OT on totals | 2,233 games | **45% of 2σ overs are OT games**; OT gradient worth 1.7 pp close vs lopsided | Matches CLA-085 C-V2 (shadow-demote close-spread NO Overs). No live use |
| I10 | C-ARC / KenPom-type contribution | CLA-561 | Team-total anchor stat-level only | No NCAAB player legs on Kalshi |

### 3.5 NCAAF (live-eligible lines; `*PROT` coverage thin)

| Idea | NCAAF analog | Data | Expected effect | Status / test plan |
|---|---|---|---|---|
| I1 | Crew penalties | CLA-518 | About 5 yd | **Closed** |
| I3/I4 | Mid/ask on lines | 64 placed legs Nov–Dec | Too thin | CLA-542: secure 25/30 label (S542-2) |
| I7 | Team O/U lean | 92 eligible games | Slope +0.96 ± 0.43 (underpowered, train n 16) | **Replicate 2027** with a full-season prior (needs Aug–Oct lines archived) |
| I9 | OT | 311 games | OT 4.8%; 1 of 9 2σ overs OT-caused | **Closed** |
| I8 | Opt-outs, depth | CLA-531 | Priced | **Closed** |

### 3.6 MLB (off-season; Kalshi K floors, totals, F5 from 2027)

| Idea | MLB analog | Data | Expected effect | Status / test plan |
|---|---|---|---|---|
| I1 | BUM / CALL / SELL umpire skill; ABS challenge map | Statcast rebuild needed | 0 vs mid on K floors | **Rejected** (CLA-199/289); re-test once 2027 assignments exist |
| I7 | Starting-pitcher O/U lean | 4,365 games | Slope −0.06 ± 0.13 on 2025; ΔBrier ±0.06 ×10⁻⁴ | **Closed** (§5) |
| I8 | Suppression, deception, fatigue, bullpen state | CLA-531, 540, 537 | Bullpen state real but priced; velocity decline is real state | Shadow (F534-MLB-1 lineup P/PA; S560-3 bf_exp) |
| I9 | Extra innings (ghost runner) | 6,347 games | 8.8% extra; 11.4% of 2σ overs; moneyline closeness +2.8 pp OT → ≤0.02 pp on a tail | **Closed** (§4.2) |
| I3 | Total is a median, not a mean | CLA-191 | Tail rung factor | Holds (`out_median_mean_tails`) |

## 4. New test A — the overtime channel across six sports (row 30)

### 4.1 Question and pre-registration

**Hypotheses**

- H571-A1: P(OT) rises as the closing line gets closer to even.
- H571-A2: OT games produce the over-tail out of proportion to their share of games.
- H571-A3: the pre-game OT gradient moves a tail leg by at least 1 pp. This is the bar for any leg filter.

**Tail definition.** r = final − close total. A tail is r ≥ 1.5σ or r ≥ 2σ, with σ per sport fixed from CLA-550. NHL uses absolute rungs because there is no closing total on disk.

### 4.2 Line-based sports

| Sport | Games | P(OT) | 1.5σ overs (OT share) | 2σ overs (OT share) | P(2σ over \| OT) | P(2σ over \| reg) | 1.5σ unders with OT |
|---|---:|---:|---:|---:|---:|---:|---:|
| NFL | 4,591 | 6.0% | 374 (10.7%) | 165 (12.7%) | 7.6% | 3.3% | 6 of 231 |
| NBA | 344 | 4.4% | 20 (15%) | 9 (33%) | 20% (3/15) | 1.8% | 0 of 21 |
| NCAAB | 2,233 | 5.3% | 146 (29.5%) | 58 (**44.8%**) | **22.0%** | 1.5% | 1 of 139 |
| NCAAF | 311 | 4.8% | 25 (4%) | 9 (11%) | 6.7% (1/15) | 2.7% | 0 of 15 |
| MLB (extra innings) | 6,347 | 8.8% | 546 (10.6%) | 281 (11.4%) | 5.7% | 4.3% | 11 of 132 |

For NBA and NCAAF, "OT share" counts OT-*caused* tails: the regulation total was below the threshold and the final was above it.

**P(OT) by closeness** (binomial SE in brackets):

| Sport | Close | Middle | Lopsided | Close − lopsided |
|---|---|---|---|---|
| NFL (\|spread\|) | ≤ 2.5: 6.28% (0.75) | 3–7: 6.59% | 7.5+: 4.34% (0.63) | +1.9 pp, z 2.0 |
| NCAAB | ≤ 3: 9.48% (1.39) | 3.5–7: 7.79%; 7.5–14: 4.67% | 14.5+: 1.24% (0.41) | +8.2 pp, z 5.7 |
| MLB (\|home ML p − 0.5\|) | < 0.05: 10.07% (0.63) | 0.05–0.15: 8.28% | ≥ 0.15: 7.30% (0.92) | +2.8 pp, z 2.5 |
| NBA | ≤ 3: 1 of 86 | 3.5–7: 8 of 125 | 7.5+: 6 of 133 | none (CLA-085) |
| NCAAF | ≤ 3.5: 4 of 97 | — | 14.5+: 1 of 64 | too thin |

**Mechanism bound.** The OT channel's effect on a tail leg is

ΔP(2σ over) ≈ [P(OT | bucket) − P(OT)] × [P(2σ over | OT) − P(2σ over | reg)]

| Sport | Close bucket | Lopsided bucket | Bound, close vs lopsided | Measured 2σ-over rate, close vs lopsided |
|---|---:|---:|---:|---|
| NCAAB | +0.86 pp | −0.83 pp | **1.69 pp** | 3.16% (14/443) vs 1.66% (12/724): 1.50 pp |
| NFL | +0.01 pp | −0.07 pp | 0.08 pp | 7.4% vs 8.4% at 1.5σ (wrong sign; other channels dominate) |
| MLB | +0.02 pp | −0.02 pp | 0.04 pp | — |

**Verdict**

- **H571-A1** holds in NFL, NCAAB and MLB, but not in NBA.
- **H571-A2** holds everywhere OT exists. OT multiplies the 2σ-over rate 1.3x (MLB) to 15x (NCAAB).
- **H571-A3** passes **only in NCAAB**, which is research-only. In NFL and MLB the pre-game channel is under 0.1 pp. That is below anything a leg filter can use, and it agrees with CLA-529/563: spread-conditioned tails are null in walk-forward.

### 4.3 NHL: parity, not spread

A game that goes past regulation is tied after 60 minutes, so its total is even. It then gains exactly one goal (the OT winner or the shootout credit). Every OT game therefore ends on an odd total. A NO Over m.5 leg can be busted by the OT goal only if regulation ended tied at m, which needs m even.

| Rung (NO Over) | Busts (final ≥ m+1) | Hit | OT/SO-caused busts | Hit if OT never happened |
|---|---:|---:|---:|---:|
| 7.5 | 1,138 | 74.9% | 0 | 74.9% |
| 8.5 | 800 | 82.4% | 142 (17.8%) | 85.5% |
| **9.5** | 336 | **92.6%** | **0** | 92.6% |
| 10.5 | 219 | 95.2% | 51 (23.3%) | 96.3% |
| 11.5 | (CLA-084) | 98.5% | 0 | 98.5% |

Sample: 4,535 games, 1,005 past regulation (22.2%), of which 324 were shootouts. OT rate by season: 20.7, 20.7, 24.8 and 22.8%.

**Use.** Rungs 9.5 and 11.5 are OT-immune; 8.5 and 10.5 are OT-exposed. The live code already rejects rungs below 9.5. For the 9.5 versus 10.5 choice, compare value per dollar of ticket at the CLA-084 fair rates:

- 9.5 at 92c: 0.926 / 0.92 = 1.0065;
- 10.5 at 95c: 0.952 / 0.95 = 1.0018.

So 10.5 is worth taking over 9.5 only when its ask is at most about 2c above the 9.5 ask. On a $2.50 ticket the gap between the two choices is about $0.01, so this is a tiebreak, not an edge. **Mirror:** an NHL game sitting at an even regulation tie (4–4 or 5–5) is live risk for 8.5 and 10.5 NO legs only. This belongs in the live scanner (CLA-075/124), not in pre-game selection.

## 5. New test B — team over/under lean against the close (row 29)

### 5.1 Definition

For each side (team; for MLB, the starting pitcher), let r be the residual (final total − closing total) of each earlier game that side played in the same season, on dates strictly before the current game. Then:

- `lean_side = Σ r_prior / (n_prior + 8)`;
- `F = lean_home + lean_away` (points, or runs for MLB);
- a game is eligible when both sides have 3 or more prior games.

The shrinkage K = 8 was fixed before looking at any outcome.

**Splits**

- NFL: train 2010–17, test 2018–26.
- MLB: train 2023–24, test 2025.
- NBA, NCAAB and NCAAF: train before the median date, test from it.

**Tail model.** Linear probability `p = base + b·(F − mean F)`, with OLS fit on the train split and p clipped to [0.005, 0.5]. It is compared with the train base rate on the test split.

### 5.2 Results (`CLA-571_scripts/p3_lean_wf.jsonl`)

| Sport | Train / test games | σ (train) | Slope of r on F, test (SE) | Over 1.5σ: base → test rate | ΔBrier ×10⁻⁴ (z) | Under 1.5σ: base → test rate | ΔBrier ×10⁻⁴ (z) |
|---|---|---:|---:|---|---|---|---|
| NFL | 1,751 / 2,023 | 13.29 | **−0.19 (0.10)** | 8.2% → 8.3% | +3.07 (1.68) | 5.5% → 4.9% | −1.02 (−0.97) |
| NBA | 140 / 156 | 17.89 | −0.43 (0.38) | 5.0% → 5.1% | −0.91 (−0.24) | 7.1% → 4.5% | +4.57 (1.17) |
| NCAAB | 798 / 816 | 16.78 | +0.16 (0.13) | 7.6% → 6.3% | +0.30 (0.31) | 5.3% → 6.5% | −0.16 (−0.56) |
| NCAAF | 16 / 76 | 16.32 | +0.94 (0.45) | 6.3% → 6.6% | −10.6 (−0.32) | 6.3% → 0% | unusable (train n 16) |
| MLB (pitchers) | 3,270 / 1,095 | 4.36 | −0.06 (0.13) | 8.8% → 7.9% | −0.06 (−0.06) | 1.6% → 2.1% | +0.02 (0.24) |

Positive ΔBrier means the lean model is worse than the base rate.

**Test-period tertiles of F, with train cut points (n / rate):**

- **NFL under 1.5σ:** low lean 717 / 3.9%, middle 680 / 4.7%, high 626 / **6.4%**. High minus low is +2.5 pp (SE 1.2, z ≈ 2.0). Teams that have been going over are more likely to go well under: reversion. Over 1.5σ is flat (8.2 / 7.8 / 8.8%).
- **MLB over 1.5σ:** 7.6 / 9.2 / 6.6%, not monotone.
- **NCAAB over 1.5σ:** 7.1 / 4.6 / 6.8%, not monotone.

### 5.3 Verdict

- The market's closing total already absorbs everything a team's (or pitcher's) season-to-date over/under record says. In NFL it slightly over-absorbs it, which produces the mild reversion.
- No sport passes the bar of a walk-forward Brier improvement with |z| ≥ 2.
- **Agreement with a sibling brief.** CLA-573, a parallel worker finishing the same night, tested the one-game version: the lag-1 residual on its own `tg_all.jsonl` extract (NFL from 1999, MLB with team codes 2021–25). Lag-1 r was within ±0.075 in all five lined sports. This brief tests the season-to-date shrunk version and the tail events. The two are complementary looks on overlapping games, not independent replications, and both are null.
- **Rule:** an O/U record or "trend" is display-only in all six sports. It is never a booster selector, credit or veto. This extends CLA-392's NFL ATS result to totals and to NBA, NCAAB and MLB.
- **S571-1** (NFL high-lean games → under-tail risk) is logged as shadow. It is a third-order reversion with a z of 2.0 on one cut and an insignificant Brier gain, and NFL tail-total NO boosters are on the NO-Over side, where this tag says nothing.

## 6. What this means for each priority

| Priority | Effect of the harvest after cross-sport transfer |
|---|---|
| **Protected star floors (`*PROT` YES)** | Nothing new. The only floor rule that rescues tickets is the existing one: no `*PROT` YES under 96c (CLA-559 NBA z −3.3, NFL −3.0; CLA-479). NHL, NCAAF and MLB have no `*PROT` prop legs (CLA-542) |
| **Right-tail breakouts** | No harvest row predicts a breakout beyond the mid. Volume traits persist, conversion is noise (cross-sport index). OT is the biggest right-tail mechanism in NCAAB, which is excluded from live tickets |
| **Independent extreme tail-total boosters** | NHL: keep 9.5 / 11.5 (OT-immune); pay at most +2c for 10.5. NBA/NFL/MLB: OT gradient under 0.1 pp, no veto. Team O/U trend: never. Tail-total NO stays a shadow lead (CLA-388 B1, CLA-550 F550-1) |
| **Dabble 16-leg accuracy** | No change. Keep the raw `pf`; isotonic overcorrects (CLA-479). At a mean leg hit of 94.5%, P(16 of 16) = 0.945¹⁶ = 40.4%. Each leg swapped for one at 90% cuts that by a factor of 0.952. O/U trend must not be used to pick unders on Dabble either |
| **Combo multiplier efficiency** | κ is best at 85–94c and poorest at 96c+ on standard contracts (CLA-388 N3). Rung choice by value per dollar (§4.3). Leg reuse remains the leftover cost (CLA-479: 28% of ticket kills) |
| **Pre-bet / post-mortem audit** | Add `ot_tag` and `lean_points` as audit fields (display), keep the as-of lint (row 4) and Brier-first grading (row 10). Post-mortem: tag NHL tail misses `ot_or_shootout` only on even-m rungs |

## 7. Implementable output (shadow only)

### 7.1 Feature definitions

| Feature | Definition | Availability time | Use |
|---|---|---|---|
| `ot_tag` | NHL: `nhl_ot_immune_rung` if floor(line) is odd, else `nhl_ot_exposed_rung`. NFL/NCAAB/MLB: `<sport>_ot_<close\|mid\|wide\|big>` from the \|closing spread\| (MLB: \|home ML p − 0.5\|) buckets in §4.2. NBA/NCAAF: `<sport>_ot_all` | At quote time (closing line as-of) | Audit display; NCAAB research tag |
| `ot_rate_used` | P(OT \| bucket) from §4.2 / §4.3 | Static table, refreshed each season | Display |
| `ot_tail_share_bound_pp` | [P(OT \| bucket) − P(OT)] × [P(2σ \| OT) − P(2σ \| reg)] × 100 | Static | Display; never subtracted from p |
| `lean_points` | `F = Σr_home/(n_home+8) + Σr_away/(n_away+8)`, earlier dates only, same season, both n ≥ 3 | Before the game | Display only |
| `s571_1_flag` | NFL only: F in the top tertile of the trailing 8 seasons' F distribution | Before the game | Shadow tag on NFL under-tail legs |

### 7.2 Prototype

`CLA-571_scripts/cla571_xsport_guard.py` (never executed) implements `ot_exposure()`, `game_lean()` and `shadow_rows()`. It refuses any sport outside the core six, and it always writes `acted_on = false` and `stake_usd = 0.0`. Core logic:

```python
def ot_exposure(sport, line, abs_spread):
    if sport == "nhl":
        return ("nhl_ot_immune_rung", 0.2216, 0.0) if math.floor(line) % 2 == 1 \
               else ("nhl_ot_exposed_rung", 0.2216, None)
    b = spread_bucket(sport, abs_spread)          # close / mid / wide / big / all
    rate, base = OT_RATE[(sport, b)][0], OT_RATE[(sport, "all")][0]
    p_ot, p_reg = OVER2_GIVEN_OT[sport]
    return (f"{sport}_ot_{b}", rate, 100 * (rate - base) * (p_ot - p_reg))

def game_lean(home_prior, away_prior, k=8.0):     # residuals from strictly earlier dates
    if len(home_prior) < 3 or len(away_prior) < 3:
        return None
    return sum(home_prior) / (len(home_prior) + k) + sum(away_prior) / (len(away_prior) + k)
```

### 7.3 Shadow-output schema (`cla571.xsport_guard.v1`, one JSON line per candidate leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla571.xsport_guard.v1` |
| `leg_id` | str | `<ticker>:<side>` |
| `sport` | str | Core six only |
| `p_record` | float or null | Tight two-sided mid; null when the quote is wider than 2c. Never adjusted |
| `ot_tag`, `ot_rate_used`, `ot_tail_share_bound_pp` | str, float, float or null | §7.1 |
| `lean_points`, `lean_tag` | float or null, str | `lean_tag` is always `display_only` |
| `s571_1_flag` | bool | NFL only |
| `asof_ok` | bool | quote_ts < game_start_ts; false rows are excluded from grading |
| `acted_on` | bool | Always false |
| `stake_usd` | float | Always 0.0 |

Grading appends `y` (1 = hit), `graded_ts` and `holdout_released` once Blaine releases December 27+ results.

## 8. Promotion criteria

Nothing here is promotable now. Any later promotion of S571-1, or of an NCAAB OT tag if NCAAB is ever re-enabled, requires all of the following:

1. **Preregistered fit.** The rule is fixed as written in §7.1, with no re-tuning of K, buckets or tertile cuts.
2. **Forward sample.** At least 300 forward legs (NFL under-tail legs for S571-1), all on dates after the rule's freeze, logged before game start (`asof_ok`).
3. **Accuracy bar.** Forward hit-minus-mid has t ≥ 3.0 (game-clustered), and Brier improves on the mid with z ≥ 2. Both chronological halves must have the same sign.
4. **Multiple testing.** It survives the ledger: this brief adds 27 looks (21 testing a rule), and Bonferroni across the family's live candidates is applied.
5. **Untouched holdout.** One untouched holdout window agrees in sign.
6. **Sign-off.** Blaine has seen the result and said yes. Until then, no change to `tail_total_boosters.py`, `fast_parlay_placer.py`, `prewarm_pool.py`, live tickets or Dabble slips.

## 9. Multiple-testing ledger (this brief)

| Look | Count | Result |
|---|---:|---|
| P(OT) vs closeness gradient, 5 line sports | 5 | NFL z 2.0, NCAAB z 5.7, MLB z 2.5, NBA null, NCAAF thin (mechanism checks, not leg rules) |
| OT share of tails, 5 sports | 5 | Descriptive |
| NHL parity replication | 1 | Replicates CLA-084 exactly |
| Team/pitcher lean: slope + over-tail + under-tail, 5 sports | 15 | 0 with walk-forward Brier gain at \|z\| ≥ 2; NCAAF under-tail unusable |
| NFL tertile cut (S571-1) | 1 | z ≈ 2.0, shadow |
| **Total** | **27 looks (21 testing a rule)** | **0 promotions** |

The 21 rule-testing looks are the 15 lean looks, the 5 OT-gradient looks and S571-1. The 6 descriptive and replication looks are listed for completeness.

## 10. Red-team (Maya)

- **σ constants in §4** come from CLA-550's full sample. They only define which games count as tails in a descriptive table, so no rule is fitted on them. §5 re-derives σ from the train split.
- **NBA and NCAAF are small** (344 and 311 games, one season each). Their OT and lean cells are reported, but none drives a conclusion.
- **NCAAB OT dominance is real but cannot be acted on live.** NCAAB is excluded, and CLA-085 already flagged close-spread NO Overs (C-V2).
- **The MLB proxy is crude.** Its "team" is the starting pitcher, because the extract lacks an away-team field. A team-level MLB lean would need the 2027 schedule join.
- **NHL settlement.** The parity result assumes Kalshi `KXNHLTOTAL` counts the OT goal and the shootout credit, as the final score does. CLA-073's TT-13 settlement-scope audit (rules text per series) is the place to confirm this before relying on the 10.5 exposure figure. The 9.5 immunity holds either way: if shootouts were excluded, SO games would end even, but they could still not cross 9.5 from a regulation tie.
- **Same-data reuse.** NFL 2010–2026 and the NBA/NCAAB 2026-27 tables have been read by CLA-085, 392, 529, 550 and 563. The lean feature is new, but the sample is not fresh. Only the sealed December 27+ period, or 2027 seasons, can confirm anything.
- **Selection.** S571-1 was picked as the strongest of the tertile cuts after seeing them. It is logged as data-chosen, which is why it stays shadow-only.

## Appendix A. Inline one-liners not in the README

- **NBA OT-caused split.** On `nba_feat.jsonl`: `r = total − ou`, `rr = regtot − ou`; a tail is OT-caused when `r ≥ kσ and rr < kσ`. Buckets \|sp\| ≤ 3, 3.5–7, 7.5+.
- **NCAAF OT-caused split.** On `gx.jsonl`: `rr = sum(hls[0:4]) + sum(als[0:4]) − t`; OT when `hls|length > 4`.
- **NCAAB.** On `analysis_2027.jsonl`: buckets \|spread\| ≤ 3, 3.5–7, 7.5–14, 14.5+, counting `ot` within each tail.
- **MLB.** On `mlb_feat.jsonl`: `cl = |mlc − 0.5|`, buckets < 0.05, 0.05–0.10, 0.10–0.15, ≥ 0.15; extra innings when `inn > 9`.
- **NHL rungs.** `select(((.gid/10000|floor)%100) >= 2) | unique_by(.gid)`; for k in 7…11, `n(tot ≥ k)` and `n(ot and tot − 1 < k)`.
