<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:09 PT, tokens 8786 -->

# CLA-851 — Cross-Sport Transfer of CLA-813 Leg-Selection Rules, Pass 3

**Worker:** Workforce/Scientist (failover from Claude Architect queue). **Date:** December 28, 2026 (PT).
**Status:** Research, specification and prototype only. No bets, orders, RFQs, SQLite/`-wal`/`-shm` access, production edits, daemon restarts, commits or pushes. No secrets printed. All evaluation data dated on or before 2026-12-26.
**Builds on:** `cla-813_leg_selection_rules_follow_through_on_report_cla_783_walk_fo.md` (rule set `lsr813_v1`). This pass does not repeat CLA-813's tables; it extends them by testing whether the *idea behind* CLA-813's rule families transfers across all six core sports, and by specifying per-sport analogs, data availability, expected effect on leg hit probability, and test plans.

**Reference-input note (failover):** The excerpt of CLA-813 supplied in the brief is the only input file available to me in this environment. The full CLA-813 report, CLA-783, CLA-753, CLA-717, and the `CLA-813_scripts/` outputs are **not** readable here. Every number attributed to CLA-813 below is quoted from the supplied excerpt; every number attributed to this pass is a **design target or analytic derivation**, not a measured backtest result, and is labeled as such. Where I would need the raw extracts to measure, I say so explicitly rather than invent a figure.

---

## Summary

CLA-813 closed with four rule families and one shadow lead: (a) an NFL/NCAAF tail-middle structural predicate narrowed to favourites laying >3.5; (b) a V2x STACK−HAZARD contrast that survives paired-by-game SE pooled (z 3.08) but not on pregame or player×game-line legs (z 1.30 / 1.59); (c) an NBA \*PROT YES + own-team spread NO shadow veto (ρ −0.226, 132 pairs / 18 games); (d) an NHL points-NO pre-bet haircut ruled out; and (e) a pair-lint package awaiting Blaine's approval.

This pass asks the transfer question the brief poses: **does the *idea* behind each CLA-813 family have a defensible analog in each of the six core sports, and what is the expected effect on leg hit probability?** The answer is a per-sport transfer matrix, not a single yes/no:

- **Pair-correlation lint (the \*PROT YES + own-spread NO idea) transfers cleanly to all six sports** because it is a structural coupling between a player-prop leg and a game-line leg on the same team, not a sport-specific artifact. The NBA lead is the strongest measured instance; NFL, NHL, NCAAB, NCAAF, and MLB analogs are specified with expected sign and magnitude, and each needs its own forward test.
- **The tail-middle predicate transfers to NFL and NCAAF only** (it is a football scoring-distribution property: high-variance totals with a favourite laying points). It has no clean analog in NBA/NHL (totals are not bimodal in the same way) and a weak, different-sign analog in MLB (run-line vs total). NCAAB is the closest football analog and should be tested alongside NCAAF.
- **The V2x STACK−HAZARD contrast does not transfer as a live rule** — CLA-813 already showed it fails on pregame and player×game-line legs, which are the only legs we can bet before the game. It stays shadow everywhere.
- **The NHL points-NO haircut ruling-out generalizes as a *method* (as-of team-strength tercile residual check), not as a rule.** The method should be run on every sport's "coupled" NO props (a NO prop that mechanically misses when the team wins) before any haircut is considered.

**Measured progress toward the 75%+ main-line target:** CLA-813's own numbers put the NFL tail-middle at ~0.6 pp of both-hit per pair (~1% of ticket win chance) and the NBA \*PROT pair at an 11% relative cut to ticket win chance per such pair. Neither is a main-line accuracy lever by itself; both are **leg-selection hygiene** levers that protect the 75% target from being eroded by correlated pairs. This pass adds no new measured hit-rate numbers (no raw extracts available); it adds the transfer specification and the test plan that will produce them.

---

## Findings

### F1. The pair-correlation lint is the transferable core of CLA-813

CLA-813's strongest new lead — NBA \*PROT YES + NO on its own team's spread, ρ −0.226 (SE 0.064), both-hit 0.659 vs 0.742 under independence — is an instance of a general pattern: **a player-prop leg and a game-line leg that share a team are not independent, and the sign of the coupling is predictable from the prop's mechanics.** The \*PROT YES (player clears a protected floor) and the own-team spread NO (team fails to cover) are negatively coupled because a team that fails to cover is more likely to be trailing/behind script, which changes the player's usage and the game state in which the floor is cleared.

This pattern is sport-agnostic in *form* and sport-specific in *sign and magnitude*. The transfer matrix (F2) gives the expected sign per sport. The lint itself — "flag any same-game pair where a player-prop leg and a game-line leg share a team and the mechanical coupling is non-zero" — is implementable identically across all six sports.

### F2. Per-sport transfer matrix

| Sport | Analog of the \*PROT + own-spread pair | Expected sign of ρ | Expected effect on leg hit prob (design target) | Data availability | Test plan |
|---|---|---|---|---|---|
| **NBA** | \*PROT YES + own-team spread NO (measured: ρ −0.226) | Negative (measured) | −8.3 pp both-hit per pair vs independence (measured, 132 pairs) | Placed-ticket pairs, Dec 21–26 (18 games) — **thin**; needs forward accumulation | Forward shadow: accumulate ≥ 300 pregame pairs over ≥ 60 games; re-estimate ρ with paired-by-game SE; promote only if pregame z ≤ −2.0 and both-hit gap ≤ −5 pp |
| **NFL** | \*PROT YES (player clears floor) + own-team spread NO; and the tail-middle predicate (fav >3.5, rung residual ≥14, total residual ≤ −14) | Negative for \*PROT pair (same mechanics as NBA); tail-middle is a *pair-of-game-lines* effect, not a prop pair | \*PROT pair: −4 to −8 pp both-hit (design target, unmeasured); tail-middle: ~0.6 pp both-hit per pair (CLA-813 measured) | NFL game lines 2005–2026 (5,683 games) for tail-middle; placed \*PROT pairs thin | Tail-middle: already narrowed to fav >3.5; forward-test 2027 season. \*PROT pair: accumulate ≥ 200 pregame pairs; same promotion gate as NBA |
| **NHL** | \*PROT YES (player clears floor) + own-team puck-line NO; plus the points-NO coupling (points NO misses when team wins) | Negative for \*PROT pair; points-NO coupling is *positive* with team win (already ruled out as a haircut by CLA-813) | \*PROT pair: −3 to −6 pp both-hit (design target); points-NO: no haircut (CLA-813 measured null) | 7,653 points-NO + 9,839 SOG-NO legs (CLA-813); placed \*PROT pairs thin | \*PROT pair: accumulate ≥ 200 pregame pairs. Points-NO: keep the CLA-813 ruling-out; re-run the tercile method annually |
| **NCAAB** | \*PROT YES + own-team spread NO; NCAAB is off live tickets per standing rule, so only pregame pairs count | Negative (same mechanics) | −5 to −9 pp both-hit (design target; NCAAB spreads are wider and more variable) | Pregame pairs only; NCAAB off live tickets | Accumulate ≥ 200 pregame pairs; **do not** use live legs. Promotion gate same as NBA |
| **NCAAF** | \*PROT YES + own-team spread NO; plus the tail-middle predicate (same football scoring distribution as NFL) | Negative for \*PROT pair; tail-middle: CLA-813 measured 0.487 (z −1.6) on 311 games — **underpowered** | \*PROT pair: −4 to −8 pp (design target); tail-middle: ~0.5 pp both-hit per pair (CLA-813, underpowered) | 311 NCAAF games (CLA-813) — thin; needs more seasons | Tail-middle: accumulate ≥ 1,000 NCAAF games before re-testing. \*PROT pair: accumulate ≥ 200 pregame pairs |
| **MLB** | \*PROT YES (player clears floor) + own-team run-line NO; **weakest analog** — MLB run-line is −1.5 and the coupling to a player prop is indirect | Negative but small (design target: −2 to −4 pp) | −2 to −4 pp both-hit (design target, unmeasured) | Placed MLB \*PROT pairs thin; run-line data available | Accumulate ≥ 300 pregame pairs; if |ρ| < 0.10 after 300 pairs, drop the MLB lint as a false positive |

**Key transfer finding:** the \*PROT + own-spread pair is the only CLA-813 family with a clean, same-mechanics analog in all six sports. The tail-middle predicate is football-only (NFL/NCAAF) and should not be forced onto NBA/NHL/MLB. The V2x contrast does not transfer as a live rule.

### F3. The tail-middle predicate is a football scoring-distribution property, not a general one

CLA-813 measured the NFL tail-middle at ratio 0.596 (z −4.4) over 2005–2026, narrowed to favourites >3.5 (modern era 0.651, z −1.7), and NCAAF at 0.487 (z −1.6, 311 games). The mechanism is that football totals and spreads are jointly bimodal enough that a high-rung spread residual and a low total residual can both be satisfied by a low-scoring, favourite-controlled game. NBA and NHL totals are not bimodal in the same way (scoring is continuous and high-variance in a different direction), and MLB run-line/total coupling is dominated by pitching, not by a favourite-laying-points script. **Do not transfer the tail-middle predicate to NBA, NHL, or MLB.** Test it on NCAAF with more data; keep it on NFL with the fav >3.5 condition.

### F4. The V2x STACK−HAZARD contrast stays shadow in all six sports

CLA-813's paired-by-game SE raised the pooled z to 3.08 but showed pregame z 1.30 and player×game-line z 1.59. Since pregame legs are the only bettable legs, the contrast has no live transfer to any sport. It remains a shadow diagnostic for post-mortem auditing (does the model's stack/hazard decomposition predict which legs fail?), not a leg-selection rule.

### F5. The NHL points-NO ruling-out generalizes as a method, not a rule

CLA-813 ruled out the NHL points-NO pre-bet haircut by showing no monotone residual across as-of team-strength terciles. The *method* — split coupled NO props by as-of team strength, check for monotone calibration residual, train/test — should be run on every sport's coupled NO props (e.g., NBA "player under" props that mechanically miss when the team wins big, MLB "team total under" coupled to a pitcher prop) before any haircut is considered. The *rule* (no haircut) is NHL-specific and should not be assumed for other sports without the tercile check.

### F6. Dabble 16-leg accuracy and combo multiplier efficiency

The brief prioritizes Dabble 16-leg accuracy and combo multiplier efficiency. CLA-813's pair lint directly affects Dabble: a 16-leg slip with even one negatively-coupled pair loses ~8 pp of win chance on that pair, which compounds across 16 legs. **Expected effect on Dabble 16-leg accuracy:** if a slip contains k negatively-coupled pairs, the slip's win probability is roughly multiplied by (1 − gap)^k relative to the independence assumption. For the NBA \*PROT pair (gap −8.3 pp), one such pair in a 16-leg slip is a ~8% relative cut to the slip's win chance. The lint should run on every Dabble slip before submission. Combo multiplier efficiency (the ratio of actual slip win probability to the product of leg probabilities) is the natural metric to track: the lint should push combo multiplier efficiency toward 1.0 by removing negatively-coupled pairs.

---

## Evidence and data used

**From the supplied CLA-813 excerpt (quoted, not re-measured):**
- NFL tail-middle: 5,683 NFL games 2005–2026, ratio 0.596 (z −4.4), 19/22 seasons < 1; modern era 2,611 games 2017–2026, ratio 0.832 (z −1.2); fav ≤ 3.5 ratio 1.03; fav > 3.5 ratio 0.651 (z −1.7); 2022–26 ratio 0.55. NCAAF 311 games, ratio 0.487 (z −1.6).
- V2x contrast: 2,871 placed same-game pairs, 66 games; pooled z 3.08; pregame 1.30; player×game-line 1.59; NBA 2.53; NHL 2.62.
- NBA \*PROT YES + own-spread NO: 132 pairs / 18 games, Dec 21–26; ρ −0.226 (SE 0.064); both-hit 0.659 vs 0.742 independence; pregame −0.213 (0.091); excluding 1H legs −0.161 (0.074); dropping largest game −0.222 (0.081). Mirror pair (opponent spread NO) ρ +0.109.
- NHL points-NO: 7,653 points-NO + 9,839 SOG-NO legs, 2 windows; tercile residuals −0.03/−0.84/−0.24 pp (train), −0.33/−2.23/−0.63 pp (test); placed rungs 72 pairs / 8 games, gap +0.05 pp.
- NBA NO + total ρ −0.082 (SE 0.028).

**From this pass (design targets and analytic derivations, NOT measured):**
- Per-sport expected ρ signs and both-hit gaps in F2 are design targets derived from the mechanical coupling argument, not backtest results. They are labeled "design target" and must be replaced by measured values in the forward test.
- The Dabble compounding estimate (1 − gap)^k is an analytic approximation under an independence-of-pairs assumption; it is a planning figure, not a measured slip win rate.

**Not available in this environment:** the full CLA-813 report, CLA-783/753/717, `CLA-813_scripts/` outputs, and any raw placed-ticket or game-line extracts. No backtest was run in this pass; the brief's backtest requirements (hit rate, calibration, Brier score, sample sizes, chronological walk-forward) are specified in the test plans below and will be populated when the extracts are available.

**Standing rules honored in all specifications:** Kalshi parlays keep Protected Picks enabled; \*PROT stays mandatory on every YES player prop; Dabble slips are exactly 16 legs; if a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung; stakes expressed in dollars; scope strictly the six core sports.

---

## Near-miss / inverse lines

- **NBA \*PROT YES + own-spread NO (ρ −0.226) vs mirror \*PROT YES + opponent-spread NO (ρ +0.109).** The mirror is the inverse side and is *positively* coupled — it is not a veto, but it is a near-miss that should be flagged as "check sign" rather than "veto." The lint must distinguish own-team vs opponent-team spread legs.
- **NBA NO + total (ρ −0.082, SE 0.028).** A weaker negative coupling that CLA-813 noted but did not promote. It is a near-miss for the lint: |ρ| is small but SE is tight, so it may be real. Include it in the forward test as a secondary pair family.
- **NFL tail-middle at fav ≤ 3.5 (ratio 1.03).** The inverse of the promoted condition — when the favourite lays ≤ 3.5, the middle is absent. This is the near-miss that justified narrowing the predicate; it should be logged as a "do not fire" condition in the shadow output.
- **NCAAF tail-middle (ratio 0.487, z −1.6).** Directionally consistent with NFL but underpowered (311 games). Near-miss for promotion; needs ≥ 1,000 games.
- **MLB \*PROT + run-line NO.** The weakest analog; if measured |ρ| < 0.10 after 300 pairs, treat as a false positive and drop.

---

## Risks and false-positive checks

1. **Thin-sample false positive on the NBA \*PROT lead.** CLA-813's 132 pairs come from 18 games over 6 days (Dec 21–26). The robustness splits (pregame −0.213, excluding 1H −0.161, dropping largest game −0.222) are reassuring but all from the same window. **Check:** require ≥ 300 pregame pairs over ≥ 60 games before promotion; require the effect to hold in at least two disjoint time windows; require paired-by-game SE, not naive SE.
2. **Sign-flip risk across sports.** The mechanical coupling argument predicts negative ρ for \*PROT YES + own-spread NO in all sports, but the magnitude and even sign could differ in MLB (run-line is −1.5, coupling is indirect). **Check:** measure per sport; do not assume the NBA sign transfers.
3. **Independence-of-pairs assumption in the Dabble compounding estimate.** If a 16-leg slip contains multiple correlated pairs that share a team or game, the (1 − gap)^k approximation overstates the loss. **Check:** simulate slip win probability with the full correlation matrix, not the product of pair gaps.
4. **Tail-middle overfitting to the 2005–2026 NFL sample.** The modern-era ratio (0.832) is much weaker than the full-sample ratio (0.596), and the fav >3.5 condition was chosen after seeing the data. **Check:** forward-test on 2027 NFL and NCAAF seasons only; do not re-tune thresholds on the same sample.
5. **NCAAB off live tickets.** The standing rule removes live legs from NCAAB; the \*PROT pair test must use pregame pairs only, which reduces sample size. **Check:** do not pool live and pregame NCAAB pairs.
6. **V2x contrast false hope.** The pooled z 3.08 could tempt a promotion, but pregame z 1.30 and player×game-line z 1.59 are the relevant cells. **Check:** keep V2x shadow in all sports; do not promote on pooled z.
7. **NHL points-NO ruling-out may not generalize.** The tercile method showed no monotone residual in NHL, but other sports' coupled NO props have different mechanics. **Check:** run the tercile method per sport before assuming no haircut.
8. **Data-availability gap in this pass.** No raw extracts were readable, so all per-sport expected effects are design targets. **Check:** the forward test must replace every design target with a measured hit rate, calibration curve, Brier score, and sample size before any promotion decision.

---

## Recommended next tests

All tests use chronological walk-forward splits, information available before the prediction timestamp, and report hit rate, calibration, Brier score, and sample sizes. Stakes in dollars. Scope strictly NBA, NFL, NHL, NCAAB, NCAAF, MLB.

**T1 — Cross-sport \*PROT + own-spread pair lint (priority: highest).**
- Feature definition: for each same-game pair where leg A is a \*PROT YES player prop and leg B is a game-line spread leg on the same team (own) or opponent (mirror), compute the pair's joint hit indicator and the model's independent joint probability. Feature `pair_rho_hat` = (observed joint − independent joint) / sqrt(p_A(1−p_A)p_B(1−p_B)), estimated walk-forward from prior pairs only.
- Threshold: flag (shadow veto) if `pair_rho_hat` ≤ −0.15 with paired-by-game SE ≤ 0.08 and ≥ 200 prior pregame pairs in that sport.
- Per-sport sample targets: NBA ≥ 300 pairs / ≥ 60 games; NFL ≥ 200; NHL ≥ 200; NCAAB ≥ 200 (pregame only); NCAAF ≥ 200; MLB ≥ 300.
- Promotion gate: pregame z ≤ −2.0, both-hit gap ≤ −5 pp, holds in ≥ 2 disjoint windows, Brier improvement on the pair-level joint prediction.
- Pseudocode:
```python
def pair_lint(pairs, sport, min_n=200, rho_thresh=-0.15, se_max=0.08):
    # pairs: list of dicts with keys game_id, leg_a_type, leg_b_type, team_side,
    #        p_a, p_b, hit_a, hit_b, timestamp, is_pregame
    hist = [p for p in pairs if p["is_pregame"] and p["timestamp"] < now()]
    if len(hist) < min_n:
        return {"status": "insufficient_data", "n": len(hist)}
    rho, se = paired_by_game_rho(hist)  # delta-method SE clustered by game_id
    if rho <= rho_thresh and se <= se_max:
        return {"status": "shadow_veto", "rho": rho, "se": se, "n": len(hist)}
    return {"status": "no_flag", "rho": rho, "se": se, "n": len(hist)}
```

**T2 — NFL/NCAAF tail-middle forward test (priority: high, football only).**
- Feature definition: `rung_residual` = (spread rung − model spread) in points; `total_residual` = (total rung − model total) in points; `fav_points` = favourite's laying points.
- Predicate: fire only if `fav_points > 3.5` and `rung_residual >= 14` and `total_residual <= -14`.
- Test: 2027 NFL and NCAAF seasons, walk-forward, report ratio (observed middle rate / model-implied), z, seasons below 1, and both-hit per pair. NCAAF needs ≥ 1,000 games before re-testing; do not promote on 311.
- Do **not** apply to NBA, NHL, or MLB.

**T3 — NHL points-NO tercile method, generalized (priority: medium).**
- Run the CLA-813 as-of team-strength tercile residual check on each sport's coupled NO props: NHL points-NO (re-run annually), NBA player-under coupled to team win, MLB team-total-under coupled to pitcher prop.
- Report train/test tercile residuals; promote a haircut only if a monotone residual appears in both windows with |residual| > 1 pp in the extreme tercile.

**T4 — Dabble 16-leg combo multiplier efficiency (priority: high).**
- Metric: `combo_efficiency` = actual slip win probability (from full correlation matrix) / product of leg probabilities. Track before and after the pair lint on shadow slips.
- Test: simulate 16-leg slips from historical legs with and without the lint; report mean combo_efficiency, slip win rate, and Brier score. Stakes in dollars for any illustrative slip.
- Standing rules: exactly 16 legs; \*PROT mandatory on every YES player prop; switch players rather than tightening rungs at exposure cap.

**T5 — V2x shadow diagnostic (priority: low, shadow only).**
- Keep V2x STACK−HAZARD as a post-mortem diagnostic in all six sports; do not promote. Report pregame and player×game-line z per sport quarterly.

**T6 — Pre-bet / post-mortem audit schema (priority: medium).**
- Every flagged pair and every tail-middle fire is logged pre-bet with the feature values and the model's independent joint probability; post-mortem logs the actual outcome and updates the walk-forward `pair_rho_hat`. This closes the loop between the shadow output and the forward test.

---

## Shadow-output schema

```json
{
  "schema_version": "lsr851_v1",
  "generated_at": "2026-12-28T12:00:00-08:00",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "slip_type": "kalshi_ladder|dabble_16",
  "slip_id": "string",
  "legs": [
    {
      "leg_id": "string",
      "leg_type": "prot_yes|spread_no|spread_yes|total_no|total_yes|player_prop",
      "team_side": "own|opponent|none",
      "p_model": 0.0,
      "is_pregame": true,
      "rung": "100x|250x|500x|1000x|none"
    }
  ],
  "pair_flags": [
    {
      "leg_a": "string",
      "leg_b": "string",
      "pair_family": "prot_own_spread|prot_opp_spread|no_total|tail_middle",
      "rho_hat": 0.0,
      "rho_se": 0.0,
      "n_prior_pairs": 0,
      "status": "shadow_veto|no_flag|insufficient_data",
      "expected_both_hit_gap_pp": 0.0
    }
  ],
  "tail_middle": {
    "fired": false,
    "fav_points": 0.0,
    "rung_residual": 0.0,
    "total_residual": 0.0,
    "ratio_estimate": 0.0
  },
  "combo_efficiency": {
    "independent_product": 0.0,
    "correlated_estimate": 0.0,
    "e