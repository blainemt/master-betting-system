# CLA-074 — Role-Locked Structural NO Ceiling Taxonomy (Injury-Proof NO Boosters)

**Author:** Claude Architect, Worker 2 · **Date:** 2026-12-26 (PT) · **Status:** research and specification only

**Scope kept.** Nothing here places a bet, creates or accepts an RFQ, edits production code, opens a database, or touches port 8787. All work is read-only on JSON, JSONL, CSV and markdown files, and every file written is under `research/claude_architect/reports/`.

**Standing rules kept throughout.** Protected Picks stays on for every Kalshi parlay. `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. NCAAB/CBB is excluded from Kalshi parlay recommendations (no row in this taxonomy is NCAAB). No NO on low or mid rungs for active rotation scorers. When a safer ceiling rung is exposure-capped, switch players; never tighten the rung. True leg hit probability ranks above quote EV. Stakes are in dollars.

**How the numbers were made.** Python and DuckDB were refused in this session, so every figure comes from single-line `jq` programs over JSONL extracts. The three extract programs and a description of each pass are in `research/claude_architect/reports/CLA-074_scripts/README.md`.

**Evidence labels.** `[T1]` outcome base rates from box scores with strictly prior-game features. `[T2]` real Kalshi legs with the last pre-tip ask and the settled result. `[RFQ]` the GB-145 live quote experiments of Dec 26. `[prior]` a number taken from an earlier report, named where used.

---

## 1. Executive summary

1. **The role-locked ceiling is real and stable.** A NO on a stat a player's role does not produce cashes 97–99% of the time at the right rung, and the rates repeat across two NBA seasons, both halves of the NHL sample and six NFL seasons `[T1]`.
   - NBA: assists NO 6+ on low-assist players 99.1% (n=1,014); rebounds NO 8+ on perimeter guards 97.8% (n=813); 3PM NO 1+ on non-shooting centers 96.7% (n=182); points NO 20+ on players averaging 8 or fewer 97.3% (n=876).
   - NHL: points NO 2+ on stay-at-home defensemen 97.1% (n=922) and on depth forwards 97.3% (n=1,012); goals NO 1+ on stay-at-home defensemen 95.3%.
   - NFL: rushing NO 80+ on backup running backs 98.1% (n=1,859); receiving NO 80+ on depth wide receivers 97.5% (n=1,849); passing NO 350+ on quarterbacks averaging 200 or fewer 98.4% (n=553).
2. **Kalshi already prices it.** On 601 real NBA NO legs that fit the safe class (class A), the hit rate was 93.2% against a mean ask of 92.8% (+0.4 points, standard error 0.7). At asks of 94¢ and up it was 95.7% against 96.3% (n=326) `[T2]`. So the case for these legs is a high, stable hit probability and independence from the rest of the ticket. It is not a price edge. Rebounds were the one family that beat its ask (+2.0 points ± 0.8 at 90¢+, n=216); treat that as a lead, since four markets were tested.
3. **Both standing rules are supported by the data.**
   - NO legs on players averaging more than 20 points hit 76.1% against an 80.9% ask (−4.8 points, n=276). At asks of 90¢+ they hit 72.7% against 91.4% (−18.7 points ± 5.7, n=44) `[T2]`.
   - Dropping one rung tighter multiplies the miss rate by 2.3 to 10.6 depending on the family `[T1]`. Real legs on the tight rung (class B) ran −0.8 points to ask (n=1,098); the safe rung ran +0.4. Another player at the same safe rung keeps the 97–99% rate, which is why switching players beats tightening.
4. **"Injury-proof" holds for the player's own injury and fails for a teammate's.**
   - When the player's minutes came in 6 or more below his baseline (early exit, blowout benching, foul trouble), the safe-rung NO missed 0 times in 627 `[T1]`, and real class-A legs hit 98.2% (n=57) `[T2]`.
   - When his minutes came in 6 or more above baseline, the safe-rung miss rate rose from 1.9% to 6.2%. A bench player promoted to the starting five missed 5.2% against 1.2% for bench players who stayed on the bench. In the NFL, a carry spike occurs in 5% of backup running back games and produces 61% of that role's misses.
5. **Overtime is not a material failure mode for the safe class.** NBA safe-rung legs missed 2.0% in overtime games and 2.4% otherwise (n=149 overtime legs). NHL depth-role NO 2+ points missed 3.2% in overtime games and 3.9% overall. The only garbage-time signal is for bench players on the winning side of a 20-point game (tight-rung miss 11.9% against 6.6% in close games), and it is not statistically reliable (z = 1.3).
6. **Same-game placement destroys the booster.** All 6 same-game NO additions in the RFQ experiments lowered the best quote (marginal multiplier 0.778 to 0.998) `[RFQ]`. A 96¢ leg paid at 94% credit needs a true probability above 100% to break even. A structural NO is a booster only when its game is not already on the ticket.
7. **Outcome dependence, measured.** Two structural NO legs on the same player co-miss 3.6 times as often as independence predicts. NBA teammates are at 0.95 and opponents at 1.13. NHL teammates are at 2.0, because one goal credits up to three points `[T1]`.
8. **Routing.** Put structural NO legs on the standard series, never on the NO side of a `*PROT` series. CLA-038 found that a `*PROT` NO pays the pre-tip fair price after a first-half exit, which removes the benefit this whole category depends on `[prior]`. This does not conflict with the standing rules: YES props stay on `*PROT` and the parlay keeps Protected Picks.
9. **The production BP-87 gate and this taxonomy disagree in both directions (section 4.7).** BP-87 rule 3, added Dec 26, allows an NBA rebounds NO only at 16+ and a points NO only at 35+.
   - It blocks every class-A rebounds leg (281 real legs, 95.0% against a 92.3% ask) and 127 of 128 class-A points legs. The NBA families left are assists and 3PM, which ran 91.7% against about 94.4% on 192 real legs `[T2]`. The +0.4 class-A average in point 2 is carried by rebounds.
   - What it admits on points is the scorer tail: 85 of 86 real points NO legs at 35+ were on players averaging more than 20, and they hit 78.8% against an 85.3% ask (−6.5 ± 5.8). The base rate for NO 35+ on a player averaging more than 25 is 80.0% (n=160) `[T1]`.
   - Both legs that prompted BP-87 (Dyson Daniels 12+ rebounds, Naz Reid 25+ points) are class C here with the rung at or below the prior-20 maximum, so the taxonomy rejects them too.
   - The gate governs. Section 4.7 gives two options for the owner; nothing was changed.
10. **Gaps that limit the conclusions.**
   - No cross-game player-prop NO was quoted in the RFQ experiments. Its full-credit status is inferred from cross-game totals and spreads (96.7% to 105.7% credit).
   - There are zero graded NFL yardage legs and zero NHL goals or assists legs in the forward tracker, so NFL and most NHL rows rest on outcome base rates only.
   - No cornerback shadow data exists in the repo, and no wind effect has been validated with bet-time information `[prior: CLA-027, CLA-026]`.

**Bottom line.** Use class-A structural NO legs as independent boosters from games not otherwise on the ticket, one per player, at asks of roughly 92–96¢, after the veto stack in section 8 and inside the BP-87 gate. Expect a true hit probability near the ask (95–96% at 94¢+), not the 98% the base-rate tables show for the whole role population. While BP-87 rule 3 stands, the NBA rebounds and points rows cannot be placed, and the assists and 3PM rows that remain ran about 2.7 points under their ask, so the NBA booster case today is weaker than the class-A average suggests.

---

## 2. Data and method

### 2.1 Sources

| Sport | File | Coverage | Used for |
|---|---|---|---|
| NBA | `CLA-067_scripts/pg.jsonl` (ESPN box lines incl. 3PM/3PA) joined to `CLA-058_scripts/pg2.jsonl` (minutes baseline, starts, absences, margin, overtime) | 2026-27, 344 games on disk; after an 8-game burn-in per player: 3,296 player-games with prior minutes ≥ 15, 228 games, Nov 4 – Dec 25, 306 players | `[T1]` role base rates, failure modes, vetoes |
| NBA | `CLA-033_scripts/rows.jsonl` (rebounds, assists, points from play-by-play with expanding prior means) | 2025-26: 1,090 games (Nov 9 2025 – Apr 13 2026); 2026-27: 202 games | `[T1]` two-season replication |
| NBA | `CLA-053_scripts/nba_panel_box.jsonl` (forward tracker, last pre-tip quote per leg, settled) | 8,500 NO legs, Dec 3–25 2026, 17 slate dates, asks 0.36–0.99, all standard series | `[T2]` |
| NHL | `CLA-060_scripts/sg.jsonl` and `games.jsonl` (NHL box scores) | 2026-27; after a 10-game burn-in: 9,996 skater-games, 329 games, Nov 6 – Dec 22, 662 skaters | `[T1]` |
| NHL | `CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` | 2,107 graded `KXNHLPTS` NO legs, Dec 2026 | `[T2]` |
| NFL | `CLA-066_scripts/pg.jsonl` (weekly player stats) | 2020–2026 (2026 through week 16); scored 2021+ regular season: 25,913 player-games, 893 players | `[T1]` |
| RFQ | `research/discovery/gb145_rfq_experiments/rfq_analysis.json`, `series_table.json`, `examples.txt` | One base ticket, two rounds, Dec 26 5:06–5:19 PM PT | `[RFQ]` |

New extracts written by this brief: `CLA-074_scripts/nba_pg.jsonl`, `nhl_sg.jsonl`, `nfl_pg.jsonl`.

### 2.2 Role features (all strictly from earlier games)

Every role feature for game *g* is computed from that player's games before *g*. Nothing from the game being scored enters a feature.

- **NBA.** Window = the player's previous 20 games played (minimum 8). Features: mean minutes; assists, rebounds and 3-point attempts per 36 minutes; mean points; mean points + rebounds + assists; the maximum of each stat in the window ("L20 max"); share of those games started. Position is ESPN's coarse G / F / C label.
- **NHL.** Window = previous 25 games (minimum 10). Features: mean time on ice; goals, assists, points and shots per game; power-play goals; count of 2+ point games. Defenseman flag from the box score.
- **NFL.** Window = previous 8 games with a stat line, within one season back (minimum 6). Features: mean and maximum of targets, receiving yards, carries, rushing yards, attempts, passing yards. Team and opponent context from the previous 8 team games: opponent passing and rushing yards allowed, own team pass attempts.

Role thresholds are round numbers fixed before any rung table was read (for example assists per 36 ≤ 2.5; rebounds per 36 ≤ 4.5 for a guard; 3-point attempts per 36 ≤ 0.5; NHL time on ice under 12 minutes; NFL targets per game ≤ 2.5). They were not tuned.

### 2.3 Two evidence tiers

- **`[T1]` outcome base rate.** For each role and rung, the share of player-games in which the stat finished below the rung. Standard errors are clustered by date (NFL: by week). This answers "what is the true hit probability for the role as a whole".
- **`[T2]` real priced legs.** NO legs the tracker actually logged, with the last ask before tip and the settled result, joined to the same role features. This answers "does the listed, priced subset still hit at that rate, and how does it compare with the ask".

The two tiers differ for a known reason. Tier 1 covers every rotation player in the role every night. Tier 2 covers only the rungs Kalshi listed and the tracker logged, which lean toward players with a live chance at the rung. Tier 2 is the better guide to what a ticket will experience.

### 2.4 Settlement facts this category depends on

- A player who never takes the court is **voided** on standard and `*PROT` markets alike `[prior: CLA-039 §5.1]`. A pre-tip scratch therefore removes the leg and shrinks the payout. It is not a NO win.
- A player who appears and then leaves (injury, ejection, blowout benching) settles on actual statistics on the standard series. This is the case that helps a NO.
- On a `*PROT` series, a player who enters in the first half and never returns settles at the pre-tip fair price unless he already cleared the line `[prior: CLA-038 §1, rule text]`. A `*PROT` NO therefore loses the early-exit win. CLA-038's instruction "never route NO legs to `*PROT`" applies to every row of this taxonomy.

How often role players are scratched (NBA, 2026-27, players who played the team's previous game):

| Baseline minutes (last 10) | Team-games | Did not play | Played under 10 minutes |
|---|---|---|---|
| Under 15 | 1,079 | 28.6% | 20.4% |
| 15–24 | 1,709 | 8.4% | 6.2% |
| 24 and up | 2,550 | 6.7% | 0.7% |

These counts include announced absences. For rotation players absent from the injury feed an hour before tip, CLA-039 measured 1.9% `[prior]`. The practical point: a structural NO on a player under 15 minutes a night is voided far too often to count on as a booster.

### 2.5 Limits

1. NBA per-36 role tables rest on 228 games of one partial season. The two-season replication (section 4.2) uses per-game means because the 2025-26 source has no minutes.
2. NHL rests on 329 games of one season.
3. NFL stat rows exist only for games with at least one attempt, target or carry. Zero-opportunity games are missing; they would be NO wins, so depth-role hit rates are slightly understated.
4. Class boundaries (section 3) were drawn from the Tier-1 tables, and the Tier-2 legs fall inside the same weeks. That is a mild circularity. The replication on 2025-26 gives the same rates, so the effect is small, but Tier 2 is not a clean holdout.
5. The promotion and teammate-absence flags use who actually started and who actually sat. They are knowable about 30 minutes before tip, not earlier, so the measured veto effects are upper bounds for anything placed earlier.
6. Standard errors are clustered but not corrected for the number of cells examined. Single-cell contrasts are leads.
7. Tracker asks top out at 0.99 and the logged set is not the full board. Legs the market priced at 99¢+ are mostly absent from Tier 2.

---

## 3. The taxonomy

**Class A (safe rung).** Role-locked and Tier-1 hit rate of about 95% or higher. Eligible as a booster.
**Class B (tight rung).** Same role, one rung lower, Tier-1 hit rate about 86–95%. Not eligible as a substitute when the class-A rung is capped; switch players instead.
**Class C (not role-locked).** Creators, rebounders, volume shooters, scorers at low or mid rungs, top-line skaters, lead backs and alpha receivers. Excluded.

"Own injury" means the named player leaves early or is benched. "Teammate injury" means a same-team player ahead of him is out or leaves.

### 3.1 NBA

| ID | Leg | Role lock (prior 20 games) | Class A rung · hit `[T1]` | Class B rung · hit `[T1]` | Own injury / benching | Main failure mode |
|---|---|---|---|---|---|---|
| N1 | Assists NO | Assists per 36 ≤ 2.5 (typical case: non-passing big) | 6+ · 99.1% (n=1,014) | 4+ · 90.6% | Helps | Promotion to starter; teammate creator out |
| N1b | Assists NO | Assists per 36 2.5–5.0 | 8+ · 97.9% (n=1,418) | 6+ · 92.2% | Helps | Same |
| N2 | Rebounds NO | Guard, rebounds per 36 ≤ 4.5 | 8+ · 97.8% (n=813) | 6+ · 90.9% | Helps | Minutes spike; small-ball lineups when a big is out |
| N2b | Rebounds NO | Guard, rebounds per 36 4.5–7.0 | 10+ · 98.5% (n=661); 8+ · 95.2% | — | Helps | Same |
| N2c | Rebounds NO | Forward (wing), rebounds per 36 ≤ 4.5 | 8+ · 95.3% (n=149); 10+ · 98.7% | 6+ · 86.6% | Helps | Same; small sample |
| N3 | 3PM NO | 3-point attempts per 36 ≤ 0.5 (non-shooter) | 1+ · 95.9% all positions (n=242); centers 96.7% (n=182); 2+ · centers 98.9% | — | Helps | One late-clock heave; a role change toward the perimeter |
| N3b | 3PM NO | 3-point attempts per 36 0.5–2.5 | 3+ · 98.8% (n=242) | 2+ · 94.2% | Helps | Hot night on low volume |
| N4 | Points NO | Mean points ≤ 8 (low usage) | 20+ · 97.3% (n=876) | 15+ · 91.6% | Helps | Minutes spike with teammates out; garbage time on the winning side (weak evidence) |
| N4b | Points NO | Mean points 8–14 | 25+ · 96.9% (n=1,325) | 20+ · 89.9% | Helps | Same |
| N5 | PRA NO | Mean PRA ≤ 14 | 30+ · 97.8% (n=926) | 25+ · 94.5% | Helps | Same |
| N5b | PRA NO | Mean PRA 14–22 | 35+ · 96.2%; 40+ · 98.9% (n=1,222) | 30+ · 90.8% | Helps | Same |
| — | Excluded (class C) | Assists per 36 > 5; rebounds per 36 > 7; 3-point attempts per 36 > 5.5; mean points > 14 below the 30+ rung; mean points > 20 at any listed rung | — | — | — | Standing rule: no NO on low or mid rungs for active rotation scorers |

Placement status on Dec 26: the production BP-87 gate refuses every NBA rebounds NO below 16+ and every NBA points NO below 35+, so the class-A rungs of the rebounds and points rows above are documented here and cannot be placed while that rule stands (section 4.7). The assists, 3PM and PRA rows are not covered by that rule.

### 3.2 NHL

| ID | Leg | Role lock (prior 25 games) | Class A rung · hit `[T1]` | Class B rung · hit `[T1]` | Own injury / benching | Main failure mode |
|---|---|---|---|---|---|---|
| H1 | Goals NO | Stay-at-home defenseman (points per game < 0.20) | 1+ · 95.3% (n=922) | — | Helps | Team scores 5+; ice-time bump |
| H1b | Goals NO | Two-way defenseman (0.20–0.45) | — | 1+ · 93.2% (n=1,368) | Helps | Same |
| H1c | Goals NO | Depth forward (time on ice < 12) | 2+ · 99.7% | 1+ · 90.1% (n=1,012) | Helps | Same |
| H2 | Points NO | Stay-at-home defenseman | 2+ · 97.1%; 3+ · 99.6% | 1+ · 80.8% (a low rung, not a ceiling) | Helps | Team scores 5+ |
| H2b | Points NO | Two-way defenseman | 2+ · 96.6% | 1+ · 75.0% | Helps | Same |
| H2c | Points NO | Depth forward | 2+ · 97.3% | 1+ · 80.4% | Helps | Same |
| H2d | Points NO | Bottom-six forward (12–15 minutes) | 3+ · 99.7% | 2+ · 94.5% (n=1,853) | Helps | Same; line promotion |
| H3 | Assists NO | Stay-at-home or two-way defenseman, depth or bottom-six forward | 2+ · 98.1–99.0% | 1+ · 79–89% | Helps | Team scores 5+ |
| H4 | Points NO | Middle-six forward (15–18 minutes) | 3+ · 97.7% (n=2,155) | 2+ · 88.4% | Helps | Power-play time |
| — | Excluded (class C) | Top-line forwards (18+ minutes) and offensive defensemen (≥ 0.45) at 1+ and 2+; top-line forwards at 3+ (92.4%) | — | — | — | Real legs ran 4.3 points under ask at 3+ (section 5.3) |

### 3.3 NFL

| ID | Leg | Role lock (prior 8 games) | Class A rung · hit `[T1]` | Class B rung · hit `[T1]` | Own injury / benching | Main failure mode |
|---|---|---|---|---|---|---|
| F1 | Receiving yards NO | Depth WR (targets ≤ 2.5) | 80+ · 97.5%; 70+ · 96.1% (n=1,849) | 60+ · 94.0% | Helps | Starter ahead of him inactive or hurt in-game |
| F1b | Receiving yards NO | Rotational WR (2.5–4.5) | 100+ · 98.2% (n=3,152) | 80+ · 94.5% | Helps | Same |
| F1c | Receiving yards NO | Starting WR (4.5–7) | 125+ · 97.3% (n=3,141) | 100+ · 91.8% | Helps | Shootout script |
| F1d | Receiving yards NO | Depth TE (≤ 2.5) | 50+ · 97.0%; 60+ · 98.9% (n=1,981) | 40+ · 93.5% | Helps | Starter out |
| F1e | Receiving yards NO | Rotational TE (2.5–4.5) | 80+ · 96.8%; 100+ · 99.2% (n=1,709) | 70+ · 94.4% | Helps | Same |
| F1f | Receiving yards NO | RB with targets ≤ 2 / 2–4 | 40+ · 96.3% / 60+ · 96.8% | 30+ · 92.9% / 50+ · 94.3% | Helps | Trailing script |
| F2 | Rushing yards NO | Backup RB (carries ≤ 5) | 60+ · 95.6%; 80+ · 98.1% (n=1,859) | 50+ · 93.2% | Helps | Starter out: 5% of games, 61% of misses |
| F2b | Rushing yards NO | Committee RB (5–10) | 100+ · 95.9%; 120+ · 98.4% (n=1,892) | 80+ · 92.4% | Helps | Same: 9% of games, 69% of misses |
| F3 | Passing yards NO | QB mean ≤ 200 | 350+ · 98.4%; 325+ · 94.9% (n=553) | 300+ · 90.1% | Helps | Attempts spike when trailing |
| F3b | Passing yards NO | QB mean 200–240 | 350+ · 95.8%; 375+ · 97.7% (n=926) | 325+ · 90.9% | Helps | Same |
| — | Excluded (class C) | Alpha WR/TE (> 7 targets) below 125+; lead and workhorse RB below 120+; any QB at 300+ or lower; QB mean > 240 below 375+ (94.3%) | — | — | — | Standing rule |

Matchup overlays the brief names (shadow corners, slow pace, wind) are graded in section 6.3. None of them is strong enough to move a leg from class B to class A.

### 3.4 Independence flags

| Relation to the rest of the ticket | NBA | NHL | NFL | Use |
|---|---|---|---|---|
| Legs from **other games** | Independent in outcome. Cross-game totals and spreads were paid 96.7–105.7% of standalone odds `[RFQ]`. Player-prop NO not yet quoted. | Same | Same | **Eligible as booster** |
| **Same game**, any other leg | All 6 same-game NO additions lowered the best quote `[RFQ]` | Expect the same | Expect the same | Not a booster |
| Same game, total or team-total leg | Tight-rung misses 9.7% when the game total reached 245+ against 6.9% at 215 or lower | NO 2+ points misses 9.3% when the team scores 5+ against 0.5% at 2 or fewer | Not measured | Correlated; makers will haircut |
| Same team, YES floor on a starter | **Wrong-way risk:** if the starter exits, `*PROT` covers the YES leg but the teammate's NO gets riskier | Mild | **Strong** for same-position backups | Avoid the pairing |
| Second structural NO on the **same player** | Co-miss 3.6× independence (n=9,003 pairs) | Not measured; expect high | Not measured | One per player |
| Structural NO on a **teammate** | 0.95× (n=65,366 pairs) | **2.0×** for NO 2+ points (n=19,108 pairs) | Not measured | NHL: one per team |
| Structural NO on an **opponent** | 1.13× (n=73,204 pairs) | 0.82× (n=20,676 pairs) | Not measured | Acceptable in outcome terms, still same-game for the maker |

Co-miss counts behind the ratios: NBA same player 86 observed against 23.7 expected; NBA teammates 157 against 165.9; NBA opponents 209 against 185.6; NHL teammates 59 against 29.3; NHL opponents 26 against 31.7. Rough Poisson standard errors on the ratios are ±0.4 (same player), ±0.08 (NBA teammates and opponents), ±0.26 (NHL teammates) and ±0.16 (NHL opponents); they ignore clustering within games. The same-player and NHL-teammate ratios are clearly above 1. The NBA teammate and opponent ratios cannot be told apart from 1.

---

## 4. NBA results

### 4.1 Base rates by role and rung `[T1]`

Player-games with prior mean minutes ≥ 15. Each cell is the NO hit rate with its date-clustered standard error in points. "> max" restricts to games where the rung is above the player's L20 max.

**Assists**

| Role (assists per 36) | n | NO 4+ | NO 6+ | NO 8+ | NO 10+ | NO 6+, > max |
|---|---|---|---|---|---|---|
| Center ≤ 2.5 | 232 | 89.2 (1.8) | 98.3 (0.8) | 99.6 | 100 | 98.6 (n=217) |
| Forward ≤ 2.5 | 476 | 90.8 (1.4) | 99.2 (0.4) | 99.8 | 100 | 99.3 (n=454) |
| Guard ≤ 2.5 | 306 | 91.5 (1.5) | 99.7 (0.3) | 100 | 100 | 99.7 (n=303) |
| Center 2.5–5 | 191 | 75.4 | 91.6 (1.9) | 96.9 (1.3) | 99.5 | 94.4 (n=89) |
| Forward 2.5–5 | 569 | 76.3 | 92.4 (1.1) | 98.2 (0.6) | 100 | 96.7 (n=362) |
| Guard 2.5–5 | 658 | 70.7 | 92.1 (1.1) | 98.0 (0.5) | 99.2 | 95.9 (n=320) |
| Guard > 5 (creator) | 664 | 27.9 | 56.5 | 78.8 (1.5) | 90.4 (0.9) | — |
| Forward > 5 | 157 | 29.3 | 56.7 | 81.5 | 89.8 | — |

The lock is the low assist rate, not the position. A non-passing guard is as safe as a non-passing center. The brief's "non-passing big" is the most common member of the group, not the definition.

**Rebounds**

| Role (rebounds per 36) | n | NO 6+ | NO 8+ | NO 10+ | NO 12+ | NO 8+, > max |
|---|---|---|---|---|---|---|
| Guard ≤ 4.5 | 813 | 90.9 (1.1) | 97.8 (0.5) | 99.6 | 100 | 97.7 (n=705) |
| Guard 4.5–7 | 661 | 83.2 | 95.2 (0.8) | 98.5 (0.5) | 99.7 | 97.3 (n=300) |
| Guard > 7 | 154 | 51.9 | 68.8 | 85.7 | 96.1 | — |
| Forward ≤ 4.5 | 149 | 86.6 (2.8) | 95.3 (1.5) | 98.7 | 99.3 | 94.9 (n=118) |
| Forward 4.5–7 | 466 | 68.7 | 83.3 | 94.2 (1.1) | 97.2 (0.8) | — |
| Forward > 7 | 587 | 47.9 | 67.5 | 81.8 | 90.8 (1.1) | — |
| Center > 7 | 456 | 33.3 | 50.7 | 66.9 | 82.5 (1.5) | — |

**3-pointers made**

| Role (3-point attempts per 36) | n | NO 1+ | NO 2+ | NO 3+ | NO 4+ | NO 5+ |
|---|---|---|---|---|---|---|
| Center ≤ 0.5 | 182 | 96.7 (1.4) | 98.9 (0.8) | 99.5 | 99.5 | 99.5 |
| Forward ≤ 0.5 | 50 | 92.0 (3.7) | 96.0 | 98.0 | 100 | 100 |
| Any position 0.5–2.5 | 242 | 73.1 | 94.2 | 98.8 | 99.2 | 100 |
| Forward 2.5–5.5 | 395 | 35.2 | 65.3 | 85.6 | 95.4 (1.1) | 98.0 (0.7) |
| Guard 2.5–5.5 | 405 | 36.5 | 67.4 | 87.4 | 94.1 (1.3) | 97.3 (0.8) |
| Guard > 5.5 (volume) | 1,157 | 18.9 | 43.7 | 65.1 | 81.5 (0.9) | 91.1 (0.8) |
| Forward > 5.5 | 647 | 19.9 | 43.7 | 68.0 | 84.2 | 92.3 (1.2) |

**Points and PRA**

| Role (prior mean) | n | NO 15+ | NO 20+ | NO 25+ | NO 30+ | NO 35+ |
|---|---|---|---|---|---|---|
| Points ≤ 8 | 876 | 91.6 (0.8) | 97.3 (0.5) | 99.4 | 100 | 100 |
| Points 8–14 | 1,325 | 73.3 | 89.9 (0.7) | 96.9 (0.5) | 99.1 | 99.7 |
| Points 14–20 | 623 | 42.7 | 67.6 | 85.9 (1.1) | 95.0 (0.8) | 99.0 |
| Points > 20 | 472 | 12.3 | 31.8 | 55.5 | 76.5 (1.7) | 88.3 (1.5) |

| Role (prior mean PRA) | n | NO 25+ | NO 30+ | NO 35+ | NO 40+ | NO 50+ |
|---|---|---|---|---|---|---|
| ≤ 14 | 926 | 94.5 (0.9) | 97.8 (0.4) | 99.1 | 99.7 | 99.9 |
| 14–22 | 1,222 | 77.6 | 90.8 (0.8) | 96.2 (0.5) | 98.9 | 99.8 |
| 22–32 | 821 | 44.1 | 66.4 | 82.9 | 92.8 (0.8) | 99.3 |
| > 32 | 327 | 11.0 | 23.5 | 37.0 | 57.8 | 88.1 (2.2) |

### 4.2 Stability `[T1]`

Within 2026-27, the ten core legs missed at the same rate before and after Dec 1: tight rungs 8.7% and 7.4%, safe rungs 2.4% and 2.4%.

Across seasons, with roles defined on per-game means (the 2025-26 file has no minutes) and a PRA ≥ 8 filter to stand in for rotation status:

| Leg | 2025-26 (1,090 games) | 2026-27 (202 games) |
|---|---|---|
| Low-assist (≤ 1.5 a game) NO 6+ | 99.0% (n=4,889) | 99.8% (n=848) |
| Low-assist NO 4+ | 93.8% | 93.3% |
| Mid-assist (1.5–3.5) NO 8+ | 98.2% (n=7,967) | 98.5% (n=1,231) |
| Low-rebound (≤ 3 a game) NO 8+ | 97.8% (n=4,890) | 98.2% (n=765) |
| Low-rebound NO 6+ | 91.9% | 92.8% |
| Mid-rebound (3–5) NO 10+ | 96.8% (n=6,865) | 97.6% (n=1,144) |
| Low scorer (≤ 8) NO 20+ | 97.2% (n=5,421) | 97.6% (n=860) |
| Low scorer NO 15+ | 90.1% | 91.9% |
| Secondary scorer (8–14) NO 25+ | 97.1% (n=6,826) | 97.1% (n=1,142) |
| Creator (> 3.5) NO 8+, for contrast | 79.6% | 80.3% |
| Rebounder (> 5) NO 10+, for contrast | 78.5% | 74.8% |

Points in this file are parsed from play text and match the box score on about 90% of player-games (CLA-033 note), so the points rows are approximate. Rebounds and assists match on 99%+.

### 4.3 Real Kalshi legs `[T2]`

8,500 NO legs, Dec 3–25. 6,648 matched a player who played and had 8 or more earlier games. "Diff" is hit rate minus mean ask, in points, with a date-clustered standard error.

**By class**

| Class | All legs | Ask ≥ 0.90 | Ask ≥ 0.94 |
|---|---|---|---|
| A (role-locked, safe rung) | n=601 · hit 93.2% · ask 92.8% · **+0.4 ± 0.7** | n=485 · 95.1% vs 94.8% · +0.2 ± 0.7 | n=326 · 95.7% vs 96.3% · −0.6 ± 0.8 |
| B (role-locked, tight rung) | n=1,098 · 88.9% vs 89.6% · −0.8 ± 0.8 | n=634 · 94.0% vs 94.2% · −0.2 ± 0.7 | n=377 · 95.8% vs 96.0% · −0.3 ± 0.9 |
| C (not role-locked) | n=4,949 · 80.8% vs 81.8% · **−1.0 ± 0.8** | n=1,149 · 90.9% vs 93.1% · **−2.3 ± 1.2** | n=463 · 92.2% vs 95.7% · −3.5 ± 2.5 |

Class A by market: rebounds n=281, 95.0% vs 92.3% (+2.7 ± 1.1); points n=128, 91.4% vs 91.2%; assists n=140, 91.4% vs 93.8% (−2.4 ± 1.7); threes n=52, 92.3% vs 96.2% (−3.8 ± 3.7).

Class definitions used for this table are the class-A and class-B cells of section 3.1 (PRA has no legs in the tracker), with these differences. Three neighbouring cells with similar Tier-1 rates are added: 3PM NO 5+ (class A) and NO 4+ (class B) for 2.5–5.5 attempts per 36; points NO 30+ for players averaging 14–20 (class A); rebounds NO 12+ (class A) and NO 10+ (class B) for forwards at 4.5–7 per 36. One cell is counted more strictly: assists NO 6+ on a mid-assist player (row N1b's class-B rung) sits in class C here. The exact function is in the scripts README.

**By role, the cells that carry the standing rules**

| Role and rung | n | Hit | Ask | Diff |
|---|---|---|---|---|
| Rebounds, perimeter guard, NO 8+ | 82 | 98.8% | 95.7% | +3.0 ± 1.2 |
| Rebounds, perimeter guard, NO 6+ | 203 | 90.1% | 88.8% | +1.4 ± 1.6 |
| Assists, low-assist, NO 6+ | 44 | 95.5% | 96.0% | −0.5 ± 2.7 |
| Assists, low-assist, NO 4+ | 165 | 84.8% | 88.9% | **−4.0 ± 1.9** |
| Points, mean ≤ 8, NO 15+ | 173 | 88.4% | 91.2% | −2.8 ± 2.5 |
| Points, mean 8–14, NO 20+ | 327 | 87.5% | 88.7% | −1.2 ± 1.6 |
| 3PM, non or low shooter, NO 2+ | 36 | 97.2% | 90.4% | +6.8 ± 2.7 |
| Assists, creator (> 5 per 36), all rungs | 424 | 78.3% | 81.5% | −3.2 ± 1.9 |
| Rebounds, rebounder (> 7 per 36), all rungs | 625 | 77.8% | 80.4% | −2.6 ± 2.4 |
| Points, mean > 20, all rungs | 276 | 76.1% | 80.9% | **−4.8 ± 3.0** |
| Points, mean > 20, ask ≥ 0.90 | 44 | 72.7% | 91.4% | **−18.7 ± 5.7** |

Reading:
- The safe class hits at its ask. The assists family is the weak member: the 4+ rung on a low-assist player is the single most overpriced role-locked leg in the sample.
- The excluded class loses 2–3 points to the ask once the ask is 90¢ or higher, and scorers lose far more. This is the data behind "no NO on low or mid rungs for active rotation scorers".

### 4.4 Tightening a rung against switching players

| Family | Safe rung miss `[T1]` | One rung tighter | Miss multiple |
|---|---|---|---|
| Assists, low-assist: 6+ → 4+ | 0.9% | 9.4% | 10.6× |
| Rebounds, perimeter guard: 8+ → 6+ | 2.2% | 9.1% | 4.1× |
| 3PM, low volume: 3+ → 2+ | 1.2% | 5.8% | 4.7× |
| Points, mean ≤ 8: 20+ → 15+ | 2.7% | 8.4% | 3.1× |
| Points, mean 8–14: 25+ → 20+ | 3.1% | 10.1% | 3.3× |
| PRA, mean ≤ 14: 30+ → 25+ | 2.2% | 5.5% | 2.5× |
| NHL points, stay-at-home D: 2+ → 1+ | 2.9% | 19.2% | 6.6× |
| NHL points, depth forward: 2+ → 1+ | 2.7% | 19.6% | 7.3× |
| NFL rushing, backup RB: 80+ → 60+ | 1.9% | 4.4% | 2.3× |
| NFL receiving, depth WR: 80+ → 60+ | 2.5% | 6.0% | 2.4× |
| NFL passing, QB mean ≤ 200: 350+ → 325+ | 1.6% | 5.1% | 3.2× |

A different player at the same safe rung keeps the left-hand column. The tighter rung also sits where real legs trailed their ask (class B −0.8 points; class B under a veto condition −1.4 ± 0.8, n=891). **When the class-A rung on a player is exposure-capped, move to another class-A player. The class-B rung is never the substitute.**

### 4.5 What helps and what hurts `[T1]`, with the real-leg check `[T2]`

Ten core legs: tight = assists 4+, rebounds 6+, 3PM 2+, points 15+, PRA 25+; safe = assists 6+, rebounds 8+, 3PM 1+, points 20+ (mean ≤ 8), points 25+ (mean 8–14).

| Condition (realized unless marked pregame) | Tight rung: n · miss | Safe rung: n · miss |
|---|---|---|
| All | 3,871 · 8.0% | 4,270 · 2.4% |
| **Minutes ≤ baseline − 6** (exit, benching) | 632 · **1.1%** | 627 · **0.0%** |
| Minutes within 6 of baseline | 2,532 · 6.6% | 2,874 · 1.9% |
| **Minutes ≥ baseline + 6** | 707 · **18.8%** | 769 · **6.2%** |
| Bench-role player in the starting five (known ~T−30) | 324 · 20.4% | 349 · 5.2% |
| Bench-role player, not promoted | 1,811 · 5.0% | 1,697 · 1.2% |
| Teammates newly out worth ≥ 20 baseline minutes (known ~T−30) | 1,367 · 11.0% | 1,511 · 3.4% |
| Fewer than 20 such minutes | 2,504 · 6.3% | 2,759 · 1.8% |
| Overtime game | 132 · 8.3% | 149 · 2.0% |
| Regulation game | 3,739 · 7.9% | 4,121 · 2.4% |
| Team won by 20+ | 386 · 9.1% | 394 · 2.5% |
| Team lost by 20+ | 378 · 4.0% | 380 · 1.6% |
| Final margin under 10 | 1,746 · 8.5% | 1,968 · 2.6% |
| Game total ≥ 245 | 565 · 9.7% | 619 · 3.4% |
| Game total ≤ 215 | 1,019 · 6.9% | 1,127 · 2.0% |
| Rung ≤ L20 max (pregame) | 1,577 · 10.4% | 585 · 4.1% |
| Rung > L20 max (pregame) | 2,294 · 6.3% | 3,685 · 2.1% |
| Prior minutes 15–20 (pregame) | 1,682 · 5.7% | 1,345 · 0.9% |
| Prior minutes 20–28 (pregame) | 1,533 · 8.0% | 1,983 · 2.9% |
| Prior minutes 28+ (pregame) | 656 · 13.7% | 942 · 3.4% |
| Back-to-back (pregame) | 639 · 9.2% | 693 · 2.7% |
| Expected margin ≥ +6 / ≤ −6 / within 6 (pregame proxy) | 8.5% / 8.0% / 7.5% | 2.2% / 2.4% / 2.6% |
| Minutes volatility: SD of last 10 ≥ 6 / under 6 (pregame) | 6.0% / 9.0% | 2.3% / 2.5% |

Concentration of the damage: games with minutes 6+ above baseline are 18% of legs and hold 43% of tight-rung misses (133 of 308) and 47% of safe-rung misses (48 of 102). Games with 20+ baseline minutes of teammates newly out are 35% of legs and hold 49–50% of misses.

**Garbage time by role** (bench = started 30% or fewer of the last 20)

| | Tight, bench | Tight, starter | Safe, bench | Safe, starter |
|---|---|---|---|---|
| Won by 20+ | 11.9% (n=210) | 5.7% (n=176) | 3.2% (n=190) | 2.0% (n=204) |
| Lost by 20+ | 3.1% (n=229) | 5.4% (n=149) | 0.5% (n=202) | 2.8% (n=178) |
| Close throughout (within 10 after Q3 and at the end) | 6.6% (n=737) | 10.1% (n=632) | 2.1% (n=728) | 3.1% (n=804) |

Starters in blowouts lose about 2.5 minutes and their NO legs get safer. Bench players on the winning side gain about a minute and their tight-rung NO legs look worse, but the contrast with close games is not significant (tight +5.3 points ± 4.1, z = 1.3; safe +1.1 ± 1.2, z = 0.9). Losing-side bench players do not show the spike. A pregame expected-margin proxy does not separate any of this (last-but-one row of the main table), which matches CLA-021's finding that the closing spread adds nothing to ceiling-hit prediction `[prior]`.

**Real-leg check of the minutes effect `[T2]`**

| Realized minutes vs baseline | Class A | Class B | Class C |
|---|---|---|---|
| 6+ below | 98.2% vs ask 94.0% (n=57) · +4.2 | 99.2% vs 91.3% (n=119) · +7.9 | 93.9% vs 82.9% (n=509) · +11.1 |
| Within 6 | 93.6% vs 92.8% (n=440) · +0.9 | 90.4% vs 90.0% (n=771) · +0.5 | 82.5% vs 81.8% (n=3,631) · +0.6 |
| 6+ above | 88.5% vs 92.1% (n=104) · **−3.7** | 77.4% vs 87.6% (n=208) · **−10.2** | 65.3% vs 81.1% (n=809) · **−15.8** |
| Overtime | 9 of 10 | 18 of 19 | 77.1% vs 81.4% (n=96) · −4.3 ± 7.5 |

This table is the clearest statement of what "role-locked" buys. A minutes spike costs a class-A leg 3.7 points and a class-C leg 15.8. An early exit or benching helps every class.

### 4.6 Veto stack: measured effect

Three vetoes: (1) rung ≤ L20 max; (2) bench-role player promoted to the starting five; (3) teammates newly out worth ≥ 20 baseline minutes.

| Set `[T1]` | Tight rung: n · miss | Safe rung: n · miss |
|---|---|---|
| Any veto fires | 2,451 · 10.1% | 2,007 · 3.3% |
| Passes all three | 1,420 · **4.2%** | 2,263 · **1.5%** |
| Passes the pregame-only veto (rung > L20 max) | 2,294 · 6.3% | 3,685 · 2.1% |
| Rung > L20 max and not promoted | 2,094 · 5.1% | 3,398 · 1.9% |

Date-clustered tests of the contrasts behind sections 4.5 and 4.6 `[T1]` (difference in miss rate, points):

| Contrast | Tight rung: diff ± SE · z | Safe rung: diff ± SE · z |
|---|---|---|
| Minutes ≥ baseline + 6 vs within 6 | +12.2 ± 1.9 · 6.3 | +4.4 ± 0.6 · 6.7 |
| Minutes ≤ baseline − 6 vs within 6 | −5.5 ± 0.5 · −10.1 | −1.9 ± 0.3 · −6.8 |
| Promoted bench player vs bench player not promoted | +15.3 ± 3.0 · 5.2 | +4.0 ± 1.2 · 3.2 |
| Teammates newly out ≥ 20 minutes vs fewer | +4.7 ± 1.0 · 4.5 | +1.5 ± 0.6 · 2.7 |
| Rung ≤ L20 max vs above | +4.1 ± 0.9 · 4.5 | +2.0 ± 0.9 · 2.1 |
| Prior minutes 28+ vs 15–20 | +8.0 ± 1.3 · 6.2 | +2.5 ± 0.6 · 4.3 |
| Any veto fires vs passes all three | +5.9 ± 0.9 · 6.4 | +1.8 ± 0.6 · 3.0 |
| Overtime vs regulation | +0.4 ± 2.1 · 0.2 | −0.4 ± 1.0 · −0.4 |
| Bench player, won by 20+ vs close game | +5.3 ± 4.1 · 1.3 | +1.1 ± 1.2 · 0.9 |

The minutes, promotion, vacancy, rung-reached and high-minutes contrasts are all reliable. Overtime and garbage time are not.

On real legs `[T2]`:

| Class | Passes all three | Any veto fires |
|---|---|---|
| A | n=165 · 95.2% vs ask 95.2% · 0.0 ± 0.8 | n=436 · 92.4% vs 91.9% · +0.6 ± 1.0 |
| B | n=207 · 95.2% vs 93.0% · **+2.2 ± 1.5** | n=891 · 87.4% vs 88.9% · **−1.4 ± 0.8** |
| C, ask ≥ 0.90 | n=201 · 94.5% vs 94.2% · +0.3 ± 1.4 | n=948 · 90.1% vs 92.9% · **−2.8 ± 1.3** |

Reading: the vetoes raise the hit rate in every class (class A: 95.2% against 92.4%). For class A the ask moves with them, so the gap to ask does not change. For classes B and C the ask does not fully move, and the vetoed legs are where the losses sit. Since hit probability is the priority, the stack is worth applying to class A as well.

### 4.7 Interaction with the production BP-87 gate `[T1]` `[T2]`

BP-87 was added to `research/live_snipe/preplacement_gate.py` on Dec 26 at 3:08 PM PT, after a Dyson Daniels 12+ rebounds NO broke seven tickets and a Naz Reid 25+ points NO broke two. I read the file and did not run or change it. Line numbers refer to its state at 5:52 PM PT (4,060 lines; it grew by 39 lines during this session, so they may have moved).

| Rule | What the code does | Lines |
|---|---|---|
| Rule 2 | A NO leg may sit on at most one ticket per slate. A leg is identified by its PROT-stripped ticker, or by player, series, line and side | 3551, 3774–3826 |
| Rule 3 | An NBA rebounds NO needs rung 16+ and an NBA points NO needs rung 35+, each with a side ask of at least 0.92 and a model probability of at least 0.92. No other series is covered | 3553–3563, 3850–3885 |
| Rule 4 | Refuses a leg that takes the opposite side of a leg on another ticket of the same slate | from 3917 |

**The two legs that prompted the rule were not role-locked.** Features are as of each player's last game on disk (Dec 20 and Dec 21).

| Leg | Role features | Verdict under this taxonomy |
|---|---|---|
| Dyson Daniels 12+ rebounds NO | Guard, 32 minutes, 9.4 rebounds per 36, mean 8.4, L20 max 16 | Class C: a guard above 7 per 36 has no class-A rebounds rung. Also `sn_rung_reached` (12 is below his max of 16) |
| Naz Reid 25+ points NO | Center, 33 minutes, mean 16.3 points, L20 max 28 | Class C at 25+: class A for a 14–20 mean starts at 30+. Also `sn_rung_reached` (25 is below his max of 28) |

This classifies two legs after the fact. It shows the gate and the taxonomy agree on them; it is not evidence about hit rates.

**Rule 3 is rung-absolute and the taxonomy is role-relative.** The table grades the real rebounds and points NO legs of section 4.3 (Dec 3–25, 17 slates) against rule 3. The model floor uses the calibrated probability the forward tracker logged with each leg (`cp` in the CLA-053 panel). I did not verify that the gate's `model_p` is the same number.

| Market | Rule 3 | Class | Legs | Hit | Mean ask | Diff |
|---|---|---|---|---|---|---|
| Rebounds | Block | A | 281 | 95.0% | 92.3% | +2.7 ± 1.1 |
| Rebounds | Block | B | 268 | 89.9% | 88.8% | +1.1 |
| Rebounds | Block | C | 1,173 | 79.5% | 80.2% | −0.7 |
| Rebounds | Pass | any | 0 | — | — | — |
| Points | Block | A | 127 | 91.3% | 91.2% | +0.1 |
| Points | Block | B | 500 | 87.8% | 89.5% | −1.7 ± 1.0 |
| Points | Block | C | 1,126 | 79.3% | 79.9% | −0.6 |
| Points | Pass | A | 1 | 1 of 1 | — | — |
| Points | Pass | C | 2 | 1 of 2 | 93¢ | — |

By rung alone, ignoring the ask and probability floors:

| Market and rung | Legs | Hit | Mean ask | Diff |
|---|---|---|---|---|
| Points 35+ | 86 | 79.1% | 85.4% | −6.3 ± 5.6 |
| Points below 35 | 1,670 | 82.8% | 83.4% | −0.6 |
| Rebounds 16+ | 48 | 85.4% | 84.0% | +1.4 |
| Rebounds below 16 | 1,674 | 83.6% | 83.5% | +0.1 |

Three readings.

1. **Rule 3 blocks the role-locked rebounds and points legs.** Every class-A rebounds leg and 127 of 128 class-A points legs sit below the 16+ and 35+ floors. Rows N2, N2b, N2c, N4 and N4b of section 3.1 cannot be placed while the rule stands. Of those blocked legs, the ones priced at 92¢ or more hit 96.3% against 95.4% for rebounds (n=189, +0.9 ± 1.0) and 94.1% against 94.4% for points (n=68).
2. **What rule 3 admits on points is the scorer tail.** 85 of the 86 real points NO legs at 35+ were on players averaging more than 20. They hit 78.8% against an 85.3% ask (−6.5 ± 5.8). Five were priced at 92¢ or more and three hit. A 35+ NO on a 27-point scorer is a mid rung for that player, which the standing rule excludes; only the probability floor stands between rule 3 and that leg. Base rates by scoring tier (prior minutes 15+) `[T1]`:

   | Prior scoring mean | Player-games | NO 35+ | NO 40+ | NO 45+ |
   |---|---|---|---|---|
   | 20 to 25 | 312 | 92.6% | 97.8% | — |
   | Above 25 | 160 | 80.0% | 91.3% | 96.3% |

   Rebounds 16+ is safer: 98.0% for players above 7 rebounds per 36 (n=1,197) and 95.9% above 10 per 36 (n=462). No real rebounds leg at 16+ was priced at 92¢ or more, so rule 3 passed none in 17 slates.
3. **Rule 2 does not stop rung tightening.** Its leg identity includes the line. When a player's 6+ assists NO has been used on one ticket, his 4+ assists NO is a different leg and passes. For rebounds and points the rule 3 floor bounds this. For assists, 3PM, PRA, NHL and NFL legs nothing in BP-87 does, so `sn_tight_rung` is not redundant with the gate.

**What this means today.** The gate governs, and this report asks for no leg it refuses. With rule 3 in force the NBA class-A families that can be placed are assists and 3PM. Those two ran under their ask in section 4.3: 91.4% against 93.8% for assists (n=140, −2.4 ± 1.7) and 92.3% against 96.2% for 3PM (n=52, −3.8 ± 3.7). Pooled, that is 91.7% against about 94.4% on 192 legs (pooled from the two rows; no clustered error was computed). Neither gap is reliable alone, but the class-A average of +0.4 is carried by rebounds, the family the gate blocks.

**Two options for the owner.** Neither was implemented.

- **Tighten the points floor by scorer tier (recommended).** Require 40+ for a player averaging 20 to 25 and 45+ for a player averaging more than 25. This only removes legs, it matches the standing rule on rotation scorers, and the base rates above support it.
- **Admit class-A rebounds legs (not recommended yet).** A class-A rebounds leg that clears `sn_rung_reached` at the same 92¢ ask and probability floors hit 96.3% against 95.4%. That is 189 legs over 17 slates and within one standard error of the ask. It would loosen a rule written the same day after a nine-ticket loss. It should wait for the shadow log in section 11.

---

## 5. NHL results

### 5.1 Base rates by role `[T1]`

9,996 skater-games. NO hit rate, standard error in points where shown.

| Role (prior 25 games) | n | Goals 1+ | Goals 2+ | Assists 1+ | Assists 2+ | Points 1+ | Points 2+ | Points 3+ |
|---|---|---|---|---|---|---|---|---|
| D, stay-at-home (points/game < 0.20) | 922 | 95.3 (0.7) | 99.7 | 84.4 | 98.2 (0.4) | 80.8 | 97.1 (0.6) | 99.6 |
| D, two-way (0.20–0.45) | 1,368 | 93.2 (0.7) | 99.8 | 80.5 | 98.1 (0.4) | 75.0 | 96.6 (0.5) | 99.9 |
| D, offensive (≥ 0.45) | 1,053 | 88.0 (1.0) | 98.6 | 62.7 | 92.1 (0.9) | 55.7 | 87.3 (1.0) | 96.7 (0.6) |
| F, depth (ice time < 12) | 1,012 | 90.1 (1.2) | 99.7 | 88.7 | 99.0 (0.3) | 80.4 | 97.3 (0.4) | 99.7 |
| F, bottom-six (12–15) | 1,853 | 85.6 (0.6) | 98.8 | 79.3 | 98.5 (0.3) | 68.0 | 94.5 (0.6) | 99.7 |
| F, middle-six (15–18) | 2,155 | 77.7 | 97.0 (0.4) | 72.2 | 95.8 (0.4) | 56.1 | 88.4 (0.8) | 97.7 (0.3) |
| F, top line (≥ 18) | 1,633 | 68.8 | 94.8 (0.5) | 58.3 | 90.2 (0.8) | 41.6 | 76.9 (1.0) | 92.4 (0.8) |

Stability: before and after Dec 1 the core cells sit within sampling error. Stay-at-home D goals 1+ 96.6% and 94.2%; points 2+ 97.7% and 96.5%. Depth forward points 2+ 96.8% and 97.7%. Bottom-six points 2+ 94.7% and 94.3%. Home and away are the same to within a point.

### 5.2 Failure modes `[T1]`

Pooled over stay-at-home D, two-way D, depth F and bottom-six F (goals leg excludes bottom-six).

| Condition (realized) | Points NO 2+: n · miss | Goals NO 1+: n · miss | Assists NO 2+: miss |
|---|---|---|---|
| All | 5,155 · 3.9% | 3,302 · 7.1% | 1.6% |
| **Team scored 5+** | 1,146 · **9.3%** | 744 · 11.0% | 3.2% |
| Team scored 3–4 | 2,103 · 4.1% | 1,328 · 8.7% | 1.8% |
| **Team scored 2 or fewer** | 1,906 · **0.5%** | 1,230 · 3.2% | 0.3% |
| Game total 8+ | 1,296 · 7.3% | 833 · 10.9% | 2.8% |
| Game total 5 or fewer | 2,079 · 1.7% | 1,333 · 4.7% | 0.8% |
| Overtime or shootout | 1,174 · 3.2% | 756 · 5.0% | 1.3% |
| Ice time ≥ baseline + 3 | 565 · 6.9% | 395 · 11.1% | 2.5% |
| Ice time within 3 | 4,109 · 3.8% | 2,569 · 7.0% | 1.5% |
| **Ice time ≤ baseline − 3** (exit, benching) | 481 · **1.0%** | 338 · 3.8% | 0.6% |
| Won by 3+ | 1,018 · 8.4% | 647 · 11.1% | 3.5% |
| Lost by 3+ | 998 · 1.6% | 628 · 5.3% | 0.6% |
| Power-play goal in last 25 (pregame) | 665 · 5.9% | 192 · 9.4% | 1.8% |
| A 2+ point game in last 25 (pregame) | 2,114 · 4.0% | 1,017 · 9.2% | 1.3% |
| No 2+ point game in last 25 (pregame) | 3,041 · 3.9% | 2,285 · 6.2% | 1.7% |

Date-clustered tests on points NO 2+: team scored 5+ against 2 or fewer, +8.9 points ± 0.8 (z = 11.4); ice time 3+ above baseline against within 3, +3.1 ± 1.4 (z = 2.2); ice time 3+ below against within 3, −2.8 ± 0.6 (z = −4.8); power-play goal in the last 25 against none, +2.2 ± 0.9 (z = 2.6); overtime against regulation, −0.9 ± 0.5 (z = −1.7).

Reading:
- The NHL failure mode is team scoring, not overtime. Overtime adds at most one goal and at most five minutes, and 22% of skater-games in the sample went past regulation with no rise in misses.
- An ice-time drop helps, as in the NBA. An ice-time bump (a line promotion, or a short bench after an injury to someone else) nearly doubles the miss rate.
- Because misses bunch in games where the team scores 5+, a depth-role NO is strongly correlated with that game's total and team-total legs, and two such legs on teammates co-miss at twice the independent rate (59 observed, 29.3 expected, n=19,108 pairs). Opponents run below independence (26 observed, 31.7 expected).

### 5.3 Real Kalshi legs `[T2]`

Only `KXNHLPTS` is in the tracker. 1,997 of 2,107 graded NO legs matched.

| Role and rung | n | Hit | Ask | Diff |
|---|---|---|---|---|
| Top-line F, NO 2+ | 471 | 79.0% | 78.1% | +0.9 ± 2.0 |
| Top-line F, NO 3+ | 178 | 85.4% | 89.6% | **−4.3 ± 1.8** |
| Top-line F, NO 3+, ask ≥ 0.90 | 103 | 87.4% | 92.6% | −5.2 ± 2.8 |
| Middle-six F, NO 2+ | 517 | 86.3% | 85.8% | +0.5 ± 2.1 |
| Bottom-six F, NO 2+ | 187 | 90.9% | 90.2% | +0.7 ± 2.2 |
| Bottom-six F, NO 2+, ask ≥ 0.90 | 119 | 89.9% | 92.4% | −2.5 ± 2.2 |
| Offensive D, NO 2+ | 253 | 85.0% | 85.1% | −0.2 ± 1.9 |
| Two-way D, NO 2+ | 57 | 93.0% | 92.5% | +0.5 ± 5.4 |
| Depth F, NO 2+ | 10 | 10 of 10 | 92.5% | — |
| Stay-at-home D, NO 2+ | 1 | 1 of 1 | 95.0% | — |

Reading:
- The tracker holds almost no legs on the roles this brief is about (11 legs on depth forwards and stay-at-home defensemen at 2+). The NHL class-A rows are therefore untested against real prices.
- The one clear real-leg result is a warning: NO 3+ points on a top-line forward looks like a ceiling and is not one. It ran 4.3 points under its ask.
- Bottom-six legs that were listed hit 90.9%, below the 94.5% role base rate. Listing is a selection: the bottom-six players who get a market are the productive ones.

---

## 6. NFL results

### 6.1 Base rates by role `[T1]`

2021–2026 regular season. NO hit rate; week-clustered standard error in points where shown.

**Receiving yards**

| Role (prior targets per game) | n | NO 40+ | NO 50+ | NO 60+ | NO 70+ | NO 80+ | NO 100+ | NO 125+ |
|---|---|---|---|---|---|---|---|---|
| WR depth ≤ 2.5 | 1,849 | 85.6 | 90.5 (0.7) | 94.0 (0.5) | 96.1 | 97.5 (0.4) | 99.1 | 99.9 |
| WR rotational 2.5–4.5 | 3,152 | 73.3 | 81.5 | 87.4 | 91.7 (0.5) | 94.5 (0.4) | 98.2 (0.2) | 99.4 |
| WR starter 4.5–7 | 3,141 | 50.8 | 61.7 | 70.4 | 78.5 | 83.9 | 91.8 (0.4) | 97.3 (0.2) |
| WR alpha > 7 | 2,519 | 28.5 | 38.4 | 49.1 | 58.0 | 66.5 | 79.8 | 90.4 (0.6) |
| TE depth ≤ 2.5 | 1,981 | 93.5 (0.6) | 97.0 (0.4) | 98.9 | 99.5 | 99.6 | 100 | 100 |
| TE rotational 2.5–4.5 | 1,709 | 75.8 | 84.5 | 90.1 (0.7) | 94.4 (0.5) | 96.8 (0.4) | 99.2 | 99.8 |
| TE starter 4.5–7 | 1,342 | 57.2 | 70.0 | 78.9 | 85.8 | 90.7 (0.8) | 96.6 (0.5) | 98.8 |
| TE alpha > 7 | 399 | 35.6 | 49.1 | 61.2 | 70.4 | 78.7 | 88.5 | 96.2 (1.0) |

Running back receiving: targets ≤ 2 (n=3,038) NO 30+ 92.9%, 40+ 96.3%, 50+ 98.0%; targets 2–4 (n=2,711) NO 50+ 94.3%, 60+ 96.8%; targets > 4 (n=956) NO 60+ 90.7%.

**Rushing yards**

| Role (prior carries per game) | n | NO 50+ | NO 60+ | NO 70+ | NO 80+ | NO 100+ | NO 120+ |
|---|---|---|---|---|---|---|---|
| RB backup ≤ 5 | 1,859 | 93.2 (0.6) | 95.6 (0.5) | 97.0 | 98.1 (0.3) | 99.0 | 99.5 |
| RB committee 5–10 | 1,892 | 77.1 | 83.7 | 88.8 | 92.4 (0.6) | 95.9 (0.5) | 98.4 (0.3) |
| RB lead 10–15 | 1,803 | 51.9 | 63.3 | 72.8 | 79.9 | 89.2 (0.8) | 94.8 (0.5) |
| RB workhorse > 15 | 1,151 | 32.9 | 43.7 | 54.6 | 62.9 | 77.8 | 88.4 (1.0) |

**Passing yards** (quarterbacks with a prior mean of 22+ attempts and 10+ attempts in the game)

| Role (prior mean passing yards) | n | NO 275+ | NO 300+ | NO 325+ | NO 350+ | NO 375+ |
|---|---|---|---|---|---|---|
| ≤ 200 | 553 | 82.8 | 90.1 (1.2) | 94.9 (0.9) | 98.4 (0.6) | 99.5 |
| 200–240 | 926 | 74.4 | 83.7 (1.3) | 90.9 (1.0) | 95.8 (0.7) | 97.7 (0.5) |
| > 240 | 1,127 | 63.0 | 74.4 | 83.7 | 90.3 (0.9) | 94.3 (0.7) |

Season stability, 2021 through 2026: backup RB NO 60+ 96.2, 96.9, 95.9, 96.3, 93.5, 94.2; committee RB NO 100+ 94.6, 95.1, 95.1, 98.0, 96.3, 96.2; depth TE NO 50+ 95.7, 95.6, 97.5, 96.3, 98.4, 98.5; rotational WR NO 80+ 94.5, 95.9, 94.2, 94.0, 94.3, 93.8; QB (mean ≤ 240) NO 350+ 97.5, 94.9, 96.1, 98.5, 96.5, 97.1; QB NO 300+ 85.8, 85.6, 80.6, 88.9, 88.9, 86.1.

No passing rung at 300 or below is a ceiling for any quarterback group. "Passing yards NO" qualifies only at 350+ for low-volume passers.

### 6.2 Failure mode: the usage spike `[T1]`

Spike = targets ≥ prior mean + 4 (WR, TE), carries ≥ prior mean + 8 (RB), attempts ≥ prior mean + 8 (QB).

| Leg | All: n · miss | Spike games: n · miss | No spike: n · miss | Share of misses from spike games |
|---|---|---|---|---|
| Backup RB, rushing NO 60+ | 1,859 · 4.4% | 96 · **52.1%** | 1,763 · 1.8% | 61% (50 of 82) from 5% of games |
| Committee RB, rushing NO 100+ | 1,892 · 4.1% | 176 · 30.1% | 1,716 · 1.4% | 69% (53 of 77) from 9% |
| Depth WR, receiving NO 60+ | 1,849 · 6.0% | 101 · 40.6% | 1,748 · 4.0% | 37% (41 of 111) from 5% |
| Rotational WR, receiving NO 80+ | 3,152 · 5.5% | 207 · 32.9% | 2,945 · 3.6% | 39% (68 of 174) from 7% |
| Depth TE, receiving NO 50+ | 1,981 · 3.0% | 48 · 27.1% | 1,933 · 2.4% | 22% (13 of 60) from 2% |
| Rotational TE, receiving NO 70+ | 1,709 · 5.6% | 95 · 41.1% | 1,614 · 3.5% | 41% (39 of 96) from 6% |
| QB (mean ≤ 240), passing NO 300+ | 1,479 · 13.9% | 280 · 36.4% | 1,199 · 8.7% | 50% (102 of 206) from 19% |

The spike is the NFL form of the NBA promotion: the player ahead on the depth chart is inactive or leaves, and the backup inherits a starter's workload. It is the purest case of a teammate's injury hurting the NO. The pregame part of it is visible on the inactives list 90 minutes before kickoff. The in-game part is not avoidable.

The rung-above-recent-max check helps here too: backup RB NO 60+ hits 96.2% when 60 is above his 8-game max (n=1,567) and 92.1% when it is not (n=292); committee RB NO 100+ 96.6% against 92.6%; depth TE NO 50+ 97.3% against 95.2%; rotational TE NO 70+ 95.2% against 92.1%.

### 6.3 The matchup overlays the brief names

| Overlay | Evidence | Verdict |
|---|---|---|
| **Tough pass defense** (proxy for shadow corners): opponent passing yards allowed per game over its last 8 | QB NO 300+ miss 11.9% (≤ 210 allowed, n=294), 12.6% (210–240), 15.8% (> 240, n=678). Rotational WR NO 80+: 4.2%, 5.4%, 6.2%. Rotational TE NO 70+: 3.6%, 5.3%, 6.7%. Depth TE NO 50+: 3.2%, 3.6%, 2.5% (no pattern) `[T1]` | A 2–4 point modifier in the expected direction for quarterbacks and rotational receivers. Use as a tie-breaker between class-A candidates. It does not promote a class-B rung. |
| **Shadow corner** proper | No cornerback shadow or WR/CB matchup data exists anywhere in the repo. The nearest earlier test (opponent CB1 out) had mixed signs on 22 and 44 bets `[prior: CLA-027 §1, §2]` | Untestable today. Do not cite a shadow matchup as a reason for a leg. |
| **Slow pace / low pass volume**: own team pass attempts per game over its last 8 | QB NO 300+ miss 14.7% (≤ 31), 12.8% (31–35), 14.7% (> 35). Receivers: no consistent order `[T1]` | No effect once the role is fixed. The role feature already carries the team's volume. |
| **Tough run defense**: opponent rushing yards allowed over its last 8 | Backup RB NO 60+ miss 3.1% (≤ 100 allowed, n=424) against 6.4% (> 130, n=516). Committee RB NO 100+: 2.9% against 4.4% `[T1]` | A real but small modifier. Tie-breaker only. |
| **Wind** | Observed wind ≥ 15 mph went with −23.2 team passing yards [−32.8, −13.3] beyond the game line, and receiving-yard unders ran +4.6 points to no-vig (q = 0.13, n=1,263). Both use observed wind, not a forecast. A forecast ≥ 15 mph fires on about 4% of outdoor games. The 2026 weather fields are blank from week 5 `[prior: CLA-026 §1, §3]` | The direction helps passing and receiving NO legs, but nothing is validated with bet-time information and this season's inputs are missing. Treat forecast wind as a tie-breaker when a forecast exists; never as a reason to take a tighter rung. |
| **Late season** (weeks 15+) | QB NO 300+ miss 11.2% against 13.9% overall; backup RB NO 60+ 5.7% against 4.4% `[T1]` | Mixed and small. Backups play more in late-season rest games; watch the inactives list. |

---

## 7. Independence and the RFQ haircut

### 7.1 What the RFQ experiments show `[RFQ]`

Base ticket: four `*PROT` YES legs from four games, $5 target cost, best base multiplier 1.28–1.35x.

- **Same-game additions (12 observations, 6 legs × 2 rounds).** Credit ranged from 74.7% to 100.7% of the added leg's standalone odds. Seven of the 12 made the best quote worse than the base.
- **Same-game NO additions (6 observations).** Chicago spread NO at 98¢: marginal multiplier 0.986 and 0.968. Game total NO at 96¢: 0.998 and 0.972. Tre Jones NO 20+ points at 96¢: 0.778 (the best maker did not quote; two quotes in total) and 0.979. **All six lowered the payout.**
- **Cross-game additions (single legs).** Round 1: 99.0–101.0% credit on 11 legs, plus one 100¢ leg at 94.5% when the best maker stayed out. Round 2: 96.7%, 96.7%, 96.8%, 97.9%, 100.0%, 100.9% and 105.7%. Three round-2 legs priced at 98–99¢ had a marginal multiplier just under 1 (0.987–0.989).
- **Not tested.** No cross-game player-prop NO was quoted. The only player-prop NO in the experiments was same-game, and it sat on the NO side of a `*PROT` series, which is the wrong routing for this category (section 2.4).

### 7.2 Break-even arithmetic

Adding a leg with ask *a*, quoted credit *c* and true probability *p* multiplies the payout by *c / a* and the win probability by *p* (when its outcome is independent of the rest). The ticket's expected value rises only if *p > a / c*.

| Case on a $5 ticket at 1.31x ($6.55 payout) | New multiplier | Payout | Change | True probability needed |
|---|---|---|---|---|
| Independent leg at 96¢, full credit | 1.365x | $6.82 | +$0.27 | 96.0% |
| Same leg, same-game, 94% credit | 1.283x | $6.41 | −$0.14 | 102.1% (impossible) |
| Independent leg at 98¢, full credit | 1.337x | $6.68 | +$0.13 | 98.0% |
| Leg at 98¢, 95% credit | 1.270x | $6.35 | −$0.20 | 103.2% (impossible) |
| Independent leg at 92¢, full credit | 1.424x | $7.12 | +$0.57 | 92.0% |
| Same-game leg at 92¢, 94% credit | 1.339x | $6.69 | +$0.14 | 97.9% |

A structural NO at 94¢ or higher cannot pay for itself inside a game already on the ticket. It lowers the payout and adds a way to lose.

Payout lift per unit of loss probability, at full credit, using real-leg hit rates `[T2]`:

| Leg | Hit | Ask | EV multiple | Lift ÷ loss probability |
|---|---|---|---|---|
| Rebounds, perimeter guard, NO 8+ (n=82) | 98.8% | 95.7% | 1.032 | 3.7 |
| 3PM, non or low shooter, NO 2+ (n=36) | 97.2% | 90.4% | 1.075 | 3.8 |
| Class A, ask ≥ 0.90 (n=485) | 95.1% | 94.8% | 1.003 | 1.1 |
| NHL bottom-six F, points NO 2+ (n=187) | 90.9% | 90.2% | 1.008 | 1.2 |
| Assists, low-assist, NO 6+ (n=44) | 95.5% | 96.0% | 0.995 | 0.9 |
| Class C, ask ≥ 0.90 (n=1,149) | 90.9% | 93.1% | 0.976 | 0.8 |
| Points, mean ≤ 8, NO 15+ (n=173) | 88.4% | 91.2% | 0.969 | 0.8 |
| Assists, low-assist, NO 4+ (n=165) | 84.8% | 88.9% | 0.954 | 0.8 |
| NHL top-line F, points NO 3+ (n=178) | 85.4% | 89.6% | 0.953 | 0.8 |
| Points, mean > 20, ask ≥ 0.90 (n=44) | 72.7% | 91.4% | 0.795 | 0.3 |

Stacking independent class-A legs: at a true 97.8% each, one to four legs all hit 97.8%, 95.7%, 93.5% and 91.5% of the time. At 95% each (closer to the real-leg rate at 94¢+), 95.0%, 90.3%, 85.7% and 81.5%. Each booster is a real cost in ticket survival, which is why the class-B rung (90.6% each: 90.6%, 82.1%, 74.4%, 67.4%) is not acceptable as a booster.

### 7.3 Which structural NO legs are independent of the ticket's other legs

- **Independent (eligible):** a class-A NO from a game with no other leg on the ticket, on a player with no other leg on the ticket. In outcome terms these are independent by construction. In quote terms the cross-game totals and spreads were paid 96.7–105.7%; a player-prop NO needs the same test.
- **Dependent, same sign as the ticket (haircut):** a structural NO in the same game as a NO-Over total or team-total leg. Misses bunch in high-scoring games in both the NBA (9.7% against 6.9%) and the NHL (9.3% against 0.5%), so both legs tend to win together and the maker prices that.
- **Dependent, wrong-way:** a structural NO on a bench or backup player on the same team as a YES floor on the starter ahead of him. If the starter exits, `*PROT` protects the YES leg while the backup's workload jumps and the NO becomes the leg at risk. Avoid this pairing even where a quote looks fine.
- **Dependent on itself:** two structural NO legs on one player (3.6× co-miss), or two NHL points or assists NO legs on teammates (2.0×).

---

## 8. Veto filter specification

Codes use the prefix `sn_` (structural NO). "Block" removes the leg. "Log" records the flag without acting. Thresholds are the ones measured above.

| Code | Fires when | Knowable | Action | Evidence |
|---|---|---|---|---|
| `sn_not_role_locked` | The player's prior-window feature is outside the lock for the leg's family (section 3), or the rung is below the class-A rung | Pregame | Block | Class C −2.3 ± 1.2 to ask at 90¢+; scorers −18.7 ± 5.7 `[T2]` |
| `sn_tight_rung` | The rung is the class-B rung, including when the class-A rung is exposure-capped | Pregame | Block; pick another class-A player | Miss ×2.3–10.6 `[T1]`; class B −0.8, vetoed class B −1.4 ± 0.8 `[T2]` |
| `sn_rung_reached` | Rung ≤ the player's max over the prior window (NBA 20, NHL 25 for points 2+, NFL 8) | Pregame | Block | NBA safe 4.1% against 2.1%; tight 10.4% against 6.3%; NFL backup RB 7.9% against 3.8% `[T1]`. Same idea as CLA-053's `bv_ceiling_below_l20_max` |
| `sn_thin_history` | Fewer than 8 NBA, 10 NHL or 6 NFL prior games in the window, or a team change inside it | Pregame | Block | The role cannot be established; not separately measured |
| `sn_low_minutes_void` | NBA prior minutes under 15 | Pregame | Block | Did not play 28.6%; the leg voids and the payout shrinks `[T1]` |
| `sn_high_minutes` | NBA prior minutes 28+ on a tight-family leg; log on class A | Pregame | Log on class A | Safe 3.4% against 0.9% for 15–20 minutes `[T1]` |
| `sn_promoted_starter` | A bench-role player (started ≤ 30% of the window) is in tonight's starting five; NHL: listed a line or pairing higher than usual; NFL: listed as the starter | About T−30 (NFL T−90) | Block | NBA 5.2% against 1.2% safe; 20.4% against 5.0% tight `[T1]` |
| `sn_teammate_vacancy` | NBA: teammates who played the last game and are out tonight total ≥ 20 baseline minutes. NFL: a player ahead at the same position is inactive, doubtful or out | T−60 to T−30 (NFL T−90) | Block | NBA 3.4% against 1.8% safe; 11.0% against 6.3% tight. NFL spike games hold 61–69% of backup RB misses `[T1]` |
| `sn_same_game` | Another leg on the ticket is from the same game | At build | Block as booster | 6 of 6 same-game NO additions lowered the quote `[RFQ]` |
| `sn_same_player_stack` | Another structural NO on the same player | At build | Block | Co-miss 3.6× `[T1]` |
| `sn_nhl_teammate_stack` | Another NHL points or assists NO on the same team | At build | Block | Co-miss 2.0× `[T1]` |
| `sn_wrong_way_pair` | A YES floor on a same-team starter the NO player backs up | At build | Block | Mechanism in section 7.3; teammate-vacancy numbers above |
| `sn_prot_no_routing` | The NO leg is on a `*PROT` series | At build | Block; use the standard series | CLA-038: `*PROT` NO pays fair price on a first-half exit `[prior]` |
| `sn_quote_no_lift` | After adding the leg, the best quote's multiplier rises by less than half of 1 / ask − 1, or the previously best maker no longer quotes | At quote | Drop the leg and re-quote | Round-2 98–99¢ legs: marginal 0.987–0.989; a 100¢ leg lost the best maker `[RFQ]` |
| `sn_nhl_pp_role` | NHL depth-role skater with a power-play goal in the last 25 | Pregame | Log | Points NO 2+ miss 5.9% against 3.9% `[T1]` |
| `sn_bench_heavy_fav` | NBA bench-role player on a team favoured by 10+ | Pregame | Log only | Realized blowout wins 11.9% against 6.6% (tight, z = 1.3), 3.2% against 2.1% (safe, z = 0.9); not significant, and the pregame proxy shows nothing `[T1]` |
| `sn_overtime_risk` | — | — | No filter | Overtime: 2.0% against 2.4% (NBA safe), 3.2% against 3.9% (NHL) `[T1]` |
| `sn_nfl_soft_defense` | NFL opponent allows > 240 passing yards (or > 130 rushing yards) per game over its last 8 | Pregame | Log; tie-breaker | 2–4 point modifier `[T1]` |
| `sn_nfl_wind_forecast` | Forecast sustained wind ≥ 15 mph at an outdoor venue | Pregame, when a forecast exists | Log; tie-breaker in favour of passing and receiving NO | Observed-wind effect only; not validated at bet time `[prior: CLA-026]` |

Two filters a reader might expect are deliberately absent. Minutes volatility showed no adverse effect (safe 2.3% against 2.5%). The pregame expected margin showed none either.

These codes sit on top of the production gate and replace none of it. BP-85 and BP-87 are applied first (section 4.7). Under BP-87 rule 3 an NBA rebounds or points NO must also clear the 16+ or 35+ floor, which no class-A rebounds leg does.

---

## 9. Selection procedure and worked examples

### 9.1 Procedure

1. Build the role table from box scores each morning: one row per player with the prior-window features of section 2.2. Refuse to build if the newest game on disk is older than the previous slate.
2. For each standard-series NO market on the board, look up the family and the class from section 3. Keep class A only. Then apply the production gate: under BP-87 rule 3 the NBA rebounds and points candidates drop out here (section 4.7).
3. Apply the pregame vetoes: `sn_rung_reached`, `sn_thin_history`, `sn_low_minutes_void`.
4. Restrict to games with no other leg on the ticket and to players with no other leg on the ticket. NHL: one points or assists NO per team.
5. Prefer asks between about 92¢ and 96¢. Below 92¢ the leg is rarely class A. At 97¢ and above the lift is $0.20 or less on a $5 ticket at 1.31x, and the round-2 quotes show it can vanish.
6. About 30 minutes before tip (NFL: when inactives post), apply `sn_promoted_starter` and `sn_teammate_vacancy`. Drop any leg that fires and replace it with another class-A player, not with a tighter rung on the same player.
7. Quote the ticket with and without each booster and keep the booster only if the best multiplier rises (`sn_quote_no_lift`).
8. If the class-A rung on a chosen player is exposure-capped, return to step 2 and choose a different player. BP-87 rule 2 caps each NO leg at one ticket per slate, so this applies from the second ticket on.
9. Rank surviving candidates by estimated true hit probability first: Tier-2 rate for the family where one exists, Tier-1 rate discounted toward the ask otherwise. Use quote lift only to break ties.

Protected Picks stays on for the parlay and every YES prop stays on `*PROT`; the structural NO legs ride on the standard series beside them.

### 9.2 Worked examples from the Dec 26 board

Role features are as of each player's last game on disk (Dec 18–22). The 98¢ quotes come from the 5:00 PM PT snapshot in `examples.txt`, when early games were already under way, so some are in-game prices. They are shown to illustrate classification, not as recommendations.

| Board example (98¢ NO) | Role features | Family · class | Verdict |
|---|---|---|---|
| Mikel Brown Jr. 8+ rebounds | Guard, 3.1 rebounds per 36, L20 max 6, 26 minutes | N2 · A, rung above max | Fits. Base 97.8%. Check the promotion and vacancy vetoes (starts 40% of games). |
| Nic Claxton 20+ points | Center, mean 7.4 points, L20 max 17, 20 minutes, bench | N4 · A, rung above max | Fits. Base 97.3%. |
| Jakob Poeltl 4+ assists | Center, 2.0 assists per 36, L20 max 5 | N1 · **B**, rung below max | Reject. The role is right and the rung is the tight one (base 89%). His class-A rung is 6+. |
| Paul Reed 6+ assists | Forward, 3.1 assists per 36, L20 max 5 | N1b · **B** | Reject at 6+. Class A for this role is 8+. |
| Naji Marshall 20+ points | Forward, mean 10.7, L20 max 24 | N4b · **B**, rung below max | Reject. Class A for this role is 25+. |
| Naji Marshall 6+ rebounds; Jerami Grant 6+ rebounds | Forwards, 4.1 and 2.9 rebounds per 36, max 5 and 6 | N2c · **B** | Reject at 6+. Class A is 8+. |
| Max Christie 5+ threes | Guard, 8.4 attempts per 36, L20 max 3, 16.5 minutes | **C** (volume shooter) | Reject. Low minutes make it look safe; the role is not locked. |
| Santi Aldama 4+ threes | Forward, 5.5 attempts per 36, L20 max 3 | Neighbouring cell · B | Reject at 4+. |
| Baba Miller 20+ points | 12.9 minutes, mean 5.4 | `sn_low_minutes_void` | Reject as a booster: void risk near 29%. |
| Caleb Wilson 5+ threes | Last game on disk Nov 11; 8.5 attempts per 36, max 6 | **C**, stale history | Reject. |
| Parker Wotherspoon 1+ goals (NHL) | Defenseman, 0.11 points per game, 0 goals in 18 | H1 · A | Fits. Base 95.3%; a 98¢ ask is above that base rate. |
| Morgan Frost 3+ points (NHL) | Forward, 15.5 minutes, 0.36 points per game | H4 · A | Fits. Base 97.7%. |
| William Karlsson 2+ assists (NHL) | Forward, 18.2 minutes (top line) | **C** | Reject. Base 90.2%. |
| Filip Hronek 3+ points (NHL) | Defenseman, 0.64 points per game (offensive) | **C** at 3+ (96.7%) | Marginal; not role-locked. |

Of the eleven NBA examples priced at 98¢, eight are class B or C, one fails the minutes floor and two are class A. A price near 98¢ is not evidence that a leg is a structural ceiling.

The two NBA rows marked "Fits" (rebounds 8+ and points 20+) are below the BP-87 rule 3 floors of 16+ and 35+. They show how the classification works and cannot be placed while that rule stands.

---

## 10. Standing-rule compliance

| Rule | How this report applies it |
|---|---|
| No NO on low or mid rungs for active rotation scorers | Class C exclusion; `sn_not_role_locked`. Supported by the −4.8 and −18.7 point results in section 4.3. |
| Never tighten when the safer rung is exposure-capped; switch players | `sn_tight_rung`; section 4.4; step 8 of the procedure. The BP-87 one-ticket NO cap identifies a leg by its line, so the gate alone does not enforce this outside rebounds and points (section 4.7). |
| BP-87 gate (one ticket per NO leg per slate; rebounds NO 16+ and points NO 35+ only) | Treated as binding. No leg the gate refuses is recommended. Section 4.7 reports where the rule and the role data differ and leaves the decision to the owner. |
| Protected Picks on for every Kalshi parlay | Unchanged. Structural NO legs are added to a protected parlay. |
| `*PROT` mandatory on every YES player prop | Unchanged. NO legs go on the standard series (`sn_prot_no_routing`), which is the existing BP-85 behaviour per CLA-038. |
| Dabble slips exactly 16 legs | Unchanged. No Dabble under-side data was examined, so this report makes no Dabble leg recommendation. The hit-rate tables can rank a "less than" pick only where Dabble posts the same rung. |
| NCAAB/CBB excluded from Kalshi parlay recommendations | No NCAAB row exists in the taxonomy. |
| True leg hit probability over quote EV | Candidates are ranked by hit probability (step 9); class B is rejected even where its quote lift is larger. |
| Stakes in dollars | Section 7.2 uses a $5 ticket. No stake is recommended; this is research only. |

---

## 11. What is not established, and the follow-up work

1. **Cross-game player-prop NO credit.** Needs one RFQ block: the same base ticket plus a class-A NO from another game, on the standard series, in each of the five NBA families and two NHL families, quoted twice. Owner-run; this brief did not create RFQs.
2. **NHL goals and assists, and all NFL yardage legs, have no real-leg record.** The forward tracker logs `KXNHLPTS` only and holds zero graded NFL yardage legs. Logging `KXNHLGOAL`, `KXNHLAST`, `KXNFLRECYDS`, `KXNFLRSHYDS` and `KXNFLPASSYDS` NO sides at the last pre-game quote would give Tier 2 for those rows within a few weeks.
3. **Depth-role NHL legs are almost absent from the tracker** (11 legs). Either they are rarely listed in the logged ask band or rarely selected. Worth a board count by role before relying on rows H1–H3.
4. **Lineup-time inputs.** `sn_promoted_starter` and `sn_teammate_vacancy` were measured with realized lineups. A shadow log that records what the injury feed and the posted starters showed at T−30 is needed before their pregame hit can be claimed.
5. **Shadow corners and wind.** No data and no bet-time validation respectively. Both stay as log-only tie-breakers.
6. **Standard-series settlement text.** The early-exit and never-played treatment is taken from CLA-038 and CLA-039. The captured rule text there is for the `*PROT` series; confirm the standard-series wording for NHL and NFL before the first NHL or NFL structural NO is used.
7. **Rebounds beating the ask.** +2.0 ± 0.8 points at 90¢+ on 216 legs over 17 slates is the only positive gap found. It needs another month of legs before it is called an edge.
8. **A shadow build of the role table.** The classifier is about 60 lines of logic over box scores. It should run in log-only mode beside production and write family, class and veto codes per NO market, so that the Tier-2 tables here can be regenerated on untouched slates.
9. **BP-87 rule 3 against the role classes.** An owner decision, with two parts (section 4.7). The points floor of 35+ admits legs on players averaging more than 25, where the base rate is 80.0%; a tiered floor would close that. Class-A rebounds legs are blocked although they held 96.3% at 92¢+; the shadow log in item 8 should record them for a month before anyone revisits that. Whether the gate's `model_p` equals the tracker's calibrated probability also needs confirming.

---

## Appendix A. Files and reproduction

Everything is in `research/claude_architect/reports/CLA-074_scripts/`.

| File | Rows | Content |
|---|---|---|
| `nba_pg.jsonl` | 3,965 | One row per NBA player-game with 8+ earlier games: outcome line, prior-20 features, L20 maxima, and the CLA-058 context (`x`: baseline minutes, starts, absences, margin, overtime) |
| `nhl_sg.jsonl` | 9,996 | One row per NHL skater-game with 10+ earlier games: outcome line, prior-25 features, overtime flag, game total |
| `nfl_pg.jsonl` | 29,573 | One row per NFL player-game with 6+ earlier games in the window (2020–2026; analysis uses 2021+ regular season): outcome line, prior-8 features, opponent and team context |
| `README.md` | — | The three extract programs in full and a description of every analysis pass |

Checks made on the headline cells by an independent count: guard low-rebound NO 8+ 795 of 813; low-assist NO 6+ 1,005 of 1,014 and NO 4+ 919 of 1,014; non-shooting center NO 1+ 176 of 182.

## Appendix B. Definitions

- **NO hit rate:** share of player-games in which the stat finished below the rung.
- **Rung N+:** the Kalshi market "N or more"; the NO side wins when the stat is N − 1 or lower.
- **L20 max:** the highest value of the stat in the player's previous 20 games played (NFL: previous 8).
- **Baseline minutes:** mean minutes over the prior window; "6 below" and "6 above" compare tonight's minutes with it.
- **Bench role:** started 30% or fewer of the prior-window games. **Promoted:** a bench-role player who started tonight.
- **Teammates newly out:** same-team players who played the previous game and did not play tonight, summed by their baseline minutes.
- **Credit:** the share of an added leg's standalone odds (1 / ask) that the best combo quote actually paid.
- **Co-miss ratio:** observed count of pairs in which both NO legs missed, divided by the count expected if the two were independent.
- **Diff:** real-leg hit rate minus mean ask, in percentage points; the ± figure is a date-clustered standard error.
