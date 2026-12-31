<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:01 PT, tokens 8573 -->

# CLA-844 — Cross-Sport Transfer of the CLA-807 Follow-Through (pass 3)

**Role:** Architect/Professor · research, spec and prototype only · no bets, no RFQs, no production edits, no daemon restarts, no commits.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, UFC or other sports.
**Standing rules honored:** every Kalshi parlay keeps Protected Picks enabled; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; at an exposure-capped safer ceiling rung, switch player rather than tighten the rung; true leg hit probability and calibration outrank quote EV; stakes in dollars.

**Input availability — read this first.** The failover note says I have no tools beyond my own environment. The referenced input `research/claude_architect/reports/cla-807_implementation_prototype_follow_through_on_report_cla_765_li.md` was supplied to me only as an **excerpt**, and the excerpt is truncated mid-sentence in §1 item 5 ("A replacement at"). I therefore have CLA-807's headline findings (co-miss survives de-dup + walk-forward; coupling helps all-hit tickets at fixed marginals; coupling appears priced; W3 becomes a note; `p_ticket_hc` haircut-only; no positive class shift) but **not** its §6–§9 (the v3 stage, the corrected port, the shadow schema, the P2 forward test). I cannot read `CLA-807_scripts/README.md`, `CLA-765_scripts/l765.jsonl`, `CLA-650_scripts/j650.jsonl`, or any database. Everything below is a **design and transfer specification** built on the excerpt plus first-principles reasoning; every number I quote from CLA-807 is quoted as *reported by CLA-807*, not re-verified by me. Where a transfer claim needs data I cannot see, I say so and give the exact query that would settle it.

---

## Summary

CLA-807's core mechanism is **same-player, same-game outcome coupling**: a player's two YES prop series co-miss far more than independence predicts (37 co-misses vs 17.3 expected, 352 player-games, 74 games), the mechanism is realized minutes, and the coupling is *positive for all-must-hit tickets* (same-side pairs both hit +3.6 pp over independence) while appearing *partly priced* by the maker (fill efficiency falls with same-player YES pair density, z −1.75). The operational conclusion was: do not unstack (W3 becomes a note), and never apply a positive class shift to ticket probability.

The transfer question is whether this mechanism — and the four CLA-807 artifacts built on it (co-miss detector, coupling sign test, priced-stack note, haircut-only ticket probability) — generalizes across the six core sports. My assessment, stated plainly:

- **The co-miss mechanism transfers to all six sports, but its strength is inversely proportional to how much of a player's outcome is determined by a single shared quantity.** NBA and NHL (minutes/TOI) are the strong analogs. NFL skill positions and MLB pitchers are medium. NCAAB and NCAAF are weak-to-medium and confounded by role volatility and small samples.
- **The coupling sign (positive for all-hit tickets) is the more portable finding than the co-miss magnitude.** It is a statement about shared latent workload, and every sport has one. I expect it to hold in all six, with the largest effect where the shared quantity is largest (NBA minutes, NHL TOI, MLB innings).
- **The "priced" finding is the least portable and the most important to re-test per sport**, because maker pricing of same-player stacks depends on that sport's prop liquidity, which varies by an order of magnitude across the six.
- **The haircut-only ticket probability rule transfers unconditionally.** It is a calibration discipline, not a sport-specific claim, and it should be applied to every sport's ticket probability from day one.

Measured progress toward the 75%+ main-line target: I cannot report a new hit rate this pass because I have no outcome data in this environment. What I can report is that the **transfer test plan below is fully specified, with exact features, thresholds, pseudocode, a shadow schema and promotion criteria**, so the next pass with data access can execute it and produce the first cross-sport hit-rate and calibration numbers.

---

## Findings

### F1. The co-miss is a workload-coupling phenomenon, and workload coupling exists in all six sports.

CLA-807's mechanism (§3 of the excerpt) is that co-misses concentrate where a player fell 8+ minutes short of his prior 10-game mean (9 of 21, vs 1.4 expected), and that pre-game minutes volatility does not separate the cells. The transferable abstraction is:

> **A player's multiple prop series share a latent workload variable W (minutes, TOI, snaps, plate appearances, innings). When W collapses, all series on that player miss together. The co-miss rate is a function of the variance of W and the sensitivity of each series to W.**

Under that abstraction, the six sports rank by (variance of W) × (number of prop series per player) × (sensitivity of series to W):

| Sport | Workload variable W | Prop series per player (typical) | Sensitivity of series to W | Expected co-miss strength |
|---|---|---|---|---|
| NBA | Minutes | 3–5 (PTS, REB, AST, 3PM, PRA) | High — all scale with minutes | **Strong** (CLA-807 measured) |
| NHL | Time on ice (TOI) | 2–4 (SOG, points, saves for G) | High for SOG/points; saves is its own workload | **Strong** |
| MLB | Innings pitched (SP); plate appearances (hitters) | 2–4 (K, outs, hits allowed; hits, TB, RBI) | High for SP; medium for hitters | **Medium-strong** |
| NFL | Snaps / targets / carries | 2–4 (rec yds, rec, anytime TD; rush yds, rush TD) | Medium — TD is a tail event not tightly coupled to volume | **Medium** |
| NCAAB | Minutes | 2–3 (pts, reb, ast) | High but minutes are more volatile and role-dependent | **Medium, noisy** |
| NCAAF | Snaps / carries / targets | 2–3 | Medium, and prop liquidity is thin | **Weak-medium** |

**Implication for leg hit probability:** the co-miss is a *risk* to any ticket that carries two series on one player, and CLA-807 showed it is *also* a benefit to all-hit tickets at fixed marginals because miss coupling is hit coupling. The net effect on leg hit probability depends on whether the ticket is all-must-hit (Kalshi parlay, Dabble slip) or a single-leg bet. For all-must-hit tickets, the coupling **raises** the joint hit probability relative to the product of marginals, by an amount proportional to the co-miss excess. That is the quantity to measure per sport.

### F2. The coupling sign test is the portable core; the co-miss magnitude is not.

CLA-807's §2.3 result — same-side same-player YES pairs both hit 612 vs 582.0 under independence (+3.6 pp, z 1.3) — is a **sign test on the coupling**, and it is the finding most likely to transfer. The reason: it does not depend on the absolute co-miss rate, only on the sign of the dependence between two series on one player. Every sport has a positive workload coupling, so I expect the sign to be positive in all six. The magnitude will scale with the co-miss excess, which is why F1's ranking matters.

**What this means for the W3 note:** CLA-807 turned W3 UNSTACK into a note (`STACK_PRICED_check_rfq`) because unstacking at equal mid lowers the ticket's probability. That logic is sport-agnostic and should be applied to all six sports: **do not unstack same-player same-side pairs in any sport without an RFQ price check.** The note should fire in every sport where the coupling sign test is positive.

### F3. The "priced" finding must be re-tested per sport, and I expect it to fail in thin markets.

CLA-807 found fill efficiency falls with same-player YES pair density (z −1.75) on 75 Kalshi fills. That is a statement about **maker pricing of same-player stacks in NBA props**. Prop liquidity varies enormously across the six sports: NBA and NFL props are deep; NHL and MLB are moderate; NCAAB and NCAAF are thin. In thin markets, the maker may not price the coupling at all (because there is no flow to learn from), in which case the "priced" finding would be a false positive when transferred. **This is the single most important false-positive check in this brief** (see Risks §R2).

### F4. The haircut-only ticket probability rule transfers unconditionally.

CLA-807's §1 item 4: applying a positive class shift in both directions predicts 3.41 wins on 177 tickets of 25+ legs vs 1.06 from the mid product, observed 0. The rule — **never apply a positive class shift to ticket probability; use `p_ticket_hc` (haircut-only)** — is a calibration discipline, not a sport-specific claim. It should be applied to every sport's ticket probability from the first shadow run. I have no reason to expect any sport to behave differently, and the cost of applying it is zero (it only removes an optimistic bias).

### F5. The four CLA-807 artifacts map to the six sports with different data availability.

| Artifact | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Co-miss detector (player-game, ≥2 families) | Data exists (CLA-765/807) | Needs build | Needs build | Needs build, thin | Needs build, thin | Needs build |
| Coupling sign test (same-side pair hit rate vs independence) | Data exists | Needs build | Needs build | Needs build | Needs build | Needs build |
| Priced-stack note (fill efficiency vs pair density) | 75 fills (CLA-798) | Needs fills | Needs fills | Likely no fills | Likely no fills | Needs fills |
| Haircut-only ticket probability | Data exists (277 tickets) | Needs tickets | Needs tickets | Needs tickets | Needs tickets | Needs tickets |

**Data availability is the binding constraint on transfer.** NBA is the only sport with all four artifacts populated. The other five need the co-miss detector and coupling sign test built from scratch, and the priced-stack note needs fill data that may not exist for NCAAB/NCAAF.

---

## Evidence and data used

**What I used:**
- The CLA-807 excerpt supplied in the brief (headline findings, method notes, §1–§5 partial).
- First-principles reasoning about workload coupling in the six sports.
- No databases, no JSONL files, no scripts — none were available in this environment.

**What I did not use (and could not):**
- `CLA-807_scripts/README.md` (the jq programs and outputs).
- `CLA-765_scripts/l765.jsonl`, `CLA-650_scripts/j650.jsonl` (leg and ticket outcomes, Dec 3–26).
- CLA-798's 75 Kalshi fills, CLA-058's NBA box minutes, CLA-055's 35 Dabble slips.
- Any SQLite database or `-wal`/`-shm` file (prohibited by the brief).

**Numbers quoted from CLA-807 (not re-verified by me):**
- Co-miss: 37 vs 17.3 expected (WF), 352 player-games, 74 games; by pair 52 vs 19.8 (ratio 2.6, z 2.8); 9 of 12 slates; two-family player-games 15 vs 5.0.
- Coupling: same-side same-player YES pairs 612 vs 582.0 (+3.6 pp, z 1.3); opposite sides −0.7 pp (z −0.35); two NO ceilings +0.8.
- Priced: fill efficiency falls 0.076 per unit same-game pair density (HC0 SE 0.026, z −2.9); 1.45 per unit same-player YES pairs per leg (SE 0.83, z −1.75); medians 0.38 stacked vs 0.82 unstacked for 20–49 leg fills.
- Class shift: 3.41 predicted wins vs 1.06 mid product vs 0 observed on 177 tickets of 25+ legs.
- Minutes: 9 of 21 co-misses where player fell 8+ min short of prior 10-game mean (vs 1.4 expected); 6 of 144 at flat/extra minutes (vs 9.4 expected).

**Evaluation-data date rule:** all evaluation data for backtests must be dated on or before 2026-12-26. CLA-807's holdout (Dec 3–26 legs/tickets, fills ≤ Dec 26, Dabble Oct 21–Dec 11) complies. Any new cross-sport backtest in the next pass must apply the same cutoff and must not open Dec 27+ outcomes.

---

## Near-miss / inverse lines

**Near-miss lines (just below the threshold, worth watching):**
- **NFL anytime-TD props** are a near-miss for the co-miss detector: a player's rec-yards and rec-TD series share targets but TD is a tail event, so the coupling is weaker than NBA minutes. Expect co-miss excess in the 1.5–2.0× range rather than NBA's 2.1×. If it comes in below 1.3×, the NFL analog is a false positive and should be dropped from the transfer set.
- **NHL goalie saves** are a near-miss for the workload abstraction: saves are their own workload (shots faced), not a function of skater TOI, so a goalie's save-total and win props couple through a different latent variable (team defense) than a skater's SOG and points. Treat goalies as a separate stratum, not pooled with skaters.
- **MLB hitter props** (hits, TB, RBI) couple through plate appearances, but PA is capped by lineup slot and game length, so the variance of W is lower than NBA minutes. Expect a smaller co-miss excess (1.3–1.6×). If it is below 1.2×, the hitter analog is a near-miss and should be reported separately from the pitcher analog.

**Inverse lines (the coupling sign could flip):**
- **Opposite-side pairs** (YES floor + NO ceiling on one player) showed −0.7 pp in CLA-807 (z −0.35, not significant). In sports where the ceiling is a hard cap (e.g., NFL snap counts, MLB pitch counts), the opposite-side coupling could be **negative and significant** — a player who clears his floor is also more likely to clear his ceiling, which makes the NO ceiling *less* likely to hit. This is the inverse of the same-side result and should be tested explicitly in NFL and MLB, where hard caps exist. If it is significant and negative, the W3 note must be split: same-side pairs → note (do not unstack); opposite-side pairs → consider unstacking, because the coupling hurts the all-hit ticket.
- **NCAAB/NCAAF thin-market inverse:** if the maker does not price the coupling in thin markets (F3), the "priced" finding inverts — fill efficiency would *not* fall with pair density, and the note `STACK_PRICED_check_rfq` would be a false positive. The inverse test is: does fill efficiency fall with pair density in NCAAB/NCAAF fills? If there are too few fills to test, the note must be suppressed for those sports rather than assumed.

---

## Risks and false-positive checks

**R1 — Small-sample co-miss in thin sports.** NCAAB and NCAAF prop panels are thin; a co-miss excess computed on <50 player-games will have wide confidence intervals and is prone to false positives. **Check:** require ≥100 player-games and ≥20 games before reporting a co-miss excess for a sport; report the clustered SE by game; require the excess to appear on ≥60% of slates (CLA-807's NBA appeared on 9 of 12 = 75%).

**R2 — The "priced" finding is the most likely false positive on transfer.** CLA-807's fill-efficiency result rests on 75 NBA fills. In sports with fewer fills (NHL, MLB, NCAAB, NCAAF), the regression will be underpowered and could show a spurious negative slope. **Check:** require ≥50 fills per sport before running the fill-efficiency regression; report HC0 SE and the z-statistic; if |z| < 1.5, report "not priced" rather than "priced." Do not transfer the NBA "priced" conclusion to a sport without its own fills.

**R3 — Role volatility confounds the co-miss in NCAAB/NCAAF.** College players have more variable roles (foul trouble, blowouts, coaching decisions) than pros, so a co-miss could be driven by role change rather than workload collapse. **Check:** join realized minutes and test whether the co-miss concentrates in the "fell 8+ min short of prior 10-game mean" cell, as in NBA. If the co-miss is spread evenly across minutes cells, it is a role-volatility artifact, not a workload coupling, and the transfer fails for that sport.

**R4 — The coupling sign test is underpowered at z 1.3 in NBA.** CLA-807's same-side result was +3.6 pp at z 1.3 — suggestive, not conclusive. Transferring it to five more sports multiplies the multiple-testing risk. **Check:** apply a Bonferroni correction across the six sports (α = 0.05/6 ≈ 0.008) for the coupling sign test, or pre-register the sign (positive) and test one-sided. Report both the raw and corrected p-values.

**R5 — The haircut-only rule could be over-applied.** CLA-807's class-shift failure was on 25+ leg tickets. Applying the haircut-only rule to short tickets (2–5 legs) where the class shift might be well-calibrated could unnecessarily lower their probability. **Check:** stratify the class-shift test by ticket length (2–5, 6–15, 16–24, 25+) and apply the haircut-only rule only where the positive class shift is shown to be miscalibrated. For short tickets, test the class shift before banning it.

**R6 — Dabble 16-leg slips are a special case.** Dabble slips are always exactly 16 legs, which is in the "long ticket" regime where CLA-807's class-shift failure was observed. The haircut-only rule should apply to Dabble slips by default. **Check:** verify that the 35 Dabble slips in CLA-055 show the same class-shift miscalibration as the 25+ leg Kalshi tickets; if they do, the haircut-only rule is confirmed for Dabble.

**R7 — Protected Picks and `*PROT` interact with the co-miss.** Every Kalshi parlay keeps Protected Picks enabled and `*PROT` is mandatory on every YES player prop. The co-miss detector must treat `*PROT` and standard series as the same family (CLA-807's de-dup: `KXNBAREBPROT` → `KXNBAREB`). **Check:** confirm the family de-dup is applied in every sport's detector; a failure to de-dup would inflate the co-miss count (CLA-807 removed 20 player-games and 8 co-miss events from the un-deduped count).

**R8 — Exposure-cap rung switching is a confound.** The standing rule says at an exposure-capped safer ceiling rung, switch player rather than tighten the rung. This changes which player-games enter the co-miss sample. **Check:** flag player-games that entered via a rung switch and test whether they have a different co-miss rate; if they do, report the co-miss separately for switched and non-switched player-games.

---

## Recommended next tests

### T1 — Build the co-miss detector for the five non-NBA sports (priority: high)

**Feature definitions (exact):**
- `player_game_id` = (sport, game_date, player_id).
- `family` = series ticker with trailing `PROT` removed.
- `contract_first` = first placement per ticker on the slate.
- `n_families` = count of distinct families on the player-game, contract-first, one leg per family (safest rung).
- `co_miss` = 1 if `n_families` ≥ 2 and ≥2 families missed.
- `expected_co_miss` = Σ over player-games of P(≥2 misses | WF-calibrated marginals, independence).
- `wf_marginal` = walk-forward class shift over contract-first legs on earlier dates only, with the (n + 50) shrinkage from CLA-807.

**Thresholds:**
- Report co-miss excess only if `n_player_games` ≥ 100 and `n_games` ≥ 20.
- Require excess on ≥60% of slates.
- Cluster SE by game.
- Bonferroni-correct the six-sport family of tests (α = 0.008).

**Pseudocode:**
```python
def co_miss_detector(legs, sport, cutoff_date):
    # legs: contract-first, one per family, date <= cutoff_date
    legs = dedup_family(legs)  # strip PROT, keep safest rung
    legs = legs[legs.date <= cutoff_date]
    wf = walk_forward_shift(legs, shrink=50)  # earlier dates only
    pg = legs.groupby(["game_date", "player_id"])
    out = []
    for (date, pid), g in pg:
        n_fam = g.family.nunique()
        if n_fam < 2:
            continue
        misses = (g.y == 0).sum()
        p_miss = [1 - wf[g.family.iloc[i]] for i in range(len(g))]
        exp = prob_at_least_2_misses(p_miss)  # independence
        out.append(dict(sport=sport, date=date, player_id=pid,
                        n_families=n_fam, co_miss=int(misses >= 2),
                        expected=exp))
    return summarize(out, cluster="game_date")
```

### T2 — Coupling sign test per sport (priority: high)

**Feature definitions:**
- `same_side_pair` = two YES series on one player in one game (contract-first, one per family).
- `both_hit` = 1 if both series hit.
- `p_both_indep` = wf_marginal_1 × wf_marginal_2.
- `delta_pp` = (observed both-hit rate − mean p_both_indep) × 100.

**Thresholds:**
- Report `delta_pp` with clustered SE by game.
- Pre-register the sign (positive) and test one-sided; also report two-sided with Bonferroni across six sports.
- Require ≥200 same-side pairs per sport before reporting.

**Pseudocode:**
```python
def coupling_sign_test(legs, sport):
    pairs = same_player_same_side_pairs(legs)  # contract-first, dedup family
    obs = pairs.both_hit.mean()
    exp = (pairs.p1 * pairs.p2).mean()
    delta = (obs - exp) * 100
    se = clustered_se(pairs, cluster="game_date")
    return dict(sport=sport, n=len(pairs), delta_pp=delta, se=se,
                z=delta / se)
```

### T3 — Priced-stack note per sport (priority: medium, gated on fills)

**Feature definitions:**
- `fill_efficiency` = log(payout / stake × Π ask).
- `same_game_pair_density` = same-game pairs per leg.
- `same_player_yes_pair_density` = same-player YES pairs per leg.

**Thresholds:**
- Require ≥50 fills per sport before running the regression.
- Report HC0 SE and z; if |z| < 1.5, report "not priced" and suppress the note for that sport.
- Do not transfer the NBA "priced" conclusion to a sport without its own fills.

**Pseudocode:**
```python
def priced_stack_test(fills, sport):
    if len(fills) < 50:
        return dict(sport=sport, status="insufficient_fills")
    X = fills[["same_game_pair_density", "same_player_yes_pair_density"]]
    y = np.log(fills.payout / fills.stake * fills.prod_ask)
    model = sm.OLS(y, sm.add_constant(X)).fit(cov_type="HC0")
    return dict(sport=sport, status="tested",
                coef=model.params.to_dict(), z=model.tvalues.to_dict())
```

### T4 — Haircut-only ticket probability, stratified by length (priority: high)

**Feature definitions:**
- `ticket_length` = number of legs.
- `p_ticket_mid` = Π wf_marginal.
- `p_ticket_hc` = haircut-only (no positive class shift).
- `class_shift` = Σ(pv − y)/(n + 50) by class, earlier dates only.

**Thresholds:**
- Stratify by ticket length: 2–5, 6–15, 16–24, 25+.
- Apply haircut-only by default to 16+ leg tickets (including all Dabble 16-leg slips).
- For 2–5 leg tickets, test the class shift before banning it.

**Pseudocode:**
```python
def ticket_probability(tickets, sport):
    for length_bucket in [(2,5), (6,15), (16,24), (25,999)]:
        sub = tickets[(tickets.n_legs >= length_bucket[0]) &
                      (tickets.n_legs <= length_bucket[1])]
        p_mid = sub.p_ticket_mid
        p_hc = sub.p_ticket_hc
        # compare predicted wins vs observed
        report(sport, length_bucket, n=len(sub),
               pred_mid=p_mid.sum(), pred_hc=p_hc.sum(),
               observed=sub.won.sum())
```

### T5 — Shadow-output schema (priority: high)

```json
{
  "schema": "cla844.cross_sport_transfer.v1",
  "run_date": "YYYY-MM-DD",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "cutoff_date": "2026-12-26",
  "co_miss":