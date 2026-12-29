# CLA-570: Cross-sport transfer of BUM (Baseball Umpire Metric) as an official-*accuracy* grade on replay labels

Claude Architect Worker 3, 2026-12-28. This is research, specification and prototype work only. No bets, RFQs, production edits, daemon actions or commits were made. No SQLite database was opened. All analysis ran as inline `jq` over ESPN summary JSON and earlier jq extracts; `python3` needed approval and was not run. Every game from Pacific date 2026-12-27 onward is excluded, which keeps the holdout sealed. Programs, golden values and the unexecuted Python port are in `CLA-570_scripts/` (see its README).

## 1. Summary

**What this brief adds.** Sixteen earlier officials briefs tested whistle **volume** (CLA-148/156/238/246/519/527) or call **direction/composition** (CLA-541, MLB CSAE). MLB BUM itself has been tested seven times: CLA-095, 199, 289, 355, 387, 449 and 478. The piece of BUM that never crossed sports is its core idea: grade an official's **accuracy against a correctness label**, with no direction and no volume. In baseball the label is the ABS/Statcast zone. The cross-sport analog with real labels on disk is the **coach's challenge outcome** in the ESPN play-by-play. When the team keeps its timeout, the call on the floor was wrong. Those labels exist for NBA (738), NCAAB (1,255) and NFL (131 replay reviews). NHL and NCAAF have none usable.

**Findings (my reading of this run; about 24 looks at outcomes).**

1. **Official accuracy is not a measurable trait in any of the three labelled sports.** These are permutation-placebo dispersion tests of referee overturn share, with every crew assignment kept fixed:
   - NBA: chi² 81.1 vs placebo 69.8 ± 13.6 (p 0.23). 74 referees, median 29 challenges each.
   - NCAAB: 164.1 vs 174.7 ± 18.2 (p 0.72).
   - NFL: 13.9 on 16 referees, which is about what pure chance gives.

   NBA leave-one-out crew persistence of overturn share is r 0.08 on 392 games. As-of index reliability at the median prior sample is about 0.03. Contrast BUM in MLB, where the umpire-season year-over-year r is 0.71. The 2.5-inch baseball zone gives hundreds of labelled close calls per umpire per season; a coach's challenge gives fewer than two per game.
2. **The mechanism is far too small for a leg effect.** Accuracy is noise, not direction. Generously, give a 1-SD-worse NBA crew one extra wrong call per game worth ±1 point. That moves a 90% total tail by **0.04 pp** (total SD 17.4). Three extra wrong calls move it 0.11 pp. This matches CLA-387's MLB bound of 0.03 pp. The direct check also fails: as-of crew accuracy does not predict the size of the total miss against the ESPN close (r(z, |pts − close|) = +0.03, n 308; the hypothesis needs a negative sign).
3. **One leg cell looks positive, and it cannot be the mechanism. Shadow lead S570-1, weight 0.**
   - Sample: 4,008 real Kalshi NBA legs at 85c+ mid (Dec 3–25, 73 games, 15 dates).
   - Slope: **+0.63 pp per SD of as-of crew accuracy** (game-clustered SE 0.36, z 1.74; date-clustered z 1.78).
   - Terciles: low +0.10, mid +0.55, high +1.92 pp vs mid.
   - Cyclic-shift placebo: 1 of 72 shifts at or above it (one-sided 1.4%).
   - Halves: +0.71 and +0.43. Dropping the top 3 or top 5 games leaves +0.51 and +0.70.
   - Unrelated to whistle volume or composition (r −0.08 and −0.06 at the game level).
   - Walk-forward logit shift: Brier 0.075798 → 0.075735 on 3,162 legs, better on 8 of 10 days, with a stable c of 0.04–0.08.

   It is about 15× the generous mechanism bound and rides on an index that is about 97% noise. It is also the 17th officials brief, so I read it as a 73-game coincidence or a proxy for something else, most plausibly crew seniority and assignment. It is not a rule. It needs t ≥ 3 on forward data, about 11,900 85c+ legs, or roughly 44 more NBA slate-days.
4. **0 promotions.** Nothing changes for live tickets, Dabble slips or models. *PROT stays mandatory on YES player props. Protected Picks stays on. Dabble stays 16 legs. Switch player, never a tighter rung.

**Recommendation.** Close the cross-sport BUM-accuracy family for leg selection. Keep one weight-0 shadow monitor (S570-1, NBA only) with the pre-registered forward gate in §8. Do not queue more officials work in any sport unless S570-1 passes its gate.

## 2. What BUM is and which part transfers

From `research/discovery/reddit_alpha/catalog.md` §1 (thread 1yja7zz):
- BUM Raw = 100 × (1 − actual weighted misses / expected weighted misses), with miss weight −ln(1 − g). Here g is the league accuracy at that pitch location, fitted per season, edge and side.
- The grade is difficulty-adjusted, severity-weighted accuracy, separate from SELL/CALL tendency. It is stable: odd/even r 0.748, year-over-year 0.709.

It splits into three ideas:

| BUM component | What it measures | Cross-sport status before this brief |
|---|---|---|
| Volume (how many calls) | not BUM; whistle rate | closed: CLA-148/156/238/246/519/527 (≤ 1 pp per SD pre-bet in every sport) |
| Direction (which way close calls go) | SELL / CSAE | closed: CLA-541 composition null; MLB CSAE null six times |
| **Accuracy vs a correctness label, severity-weighted** | BUM proper | **untested outside MLB.** In MLB it is null and wrong-signed: CLA-387 −0.39 pp/SD, mechanism 0.03 pp |

Accuracy has no direction (CLA-199 §3.2), so its only route to a leg is **variance**: a worse official adds noise. That predicts a 90c+ leg on either side misses slightly more. The test must therefore be sign-agnostic and score **one side per rung** (CLA-478 trap); here that is the favoured side at 85c+.

## 3. Per-sport analog, data and expected effect

| Sport | Correctness label (analog of ABS zone) | On disk (pre-Dec 27) | Labels per official | Expected effect on leg hit | Verdict |
|---|---|---|---|---|---|
| MLB | Statcast/ABS zone, every take | FBQ-822 tables via CLA-289 | hundreds per season | 0.03 pp/SD (CLA-387) | null ×7, wrong sign |
| NBA | coach's challenge outcome; L2M reports (not on disk) | 447 games, 726 labelled challenges, 83 refs | median 29 | ≤ 0.04 pp/SD on a 90% total tail | trait not measurable; S570-1 shadow |
| NCAAB | coach's challenge outcome (ESPN **type ids swapped**, use text) | 2,699 games, 1,235 challenges, 744 officials | about 5 | ≤ 0.05 pp/SD; no Kalshi NCAAB player legs; NCAAB excluded live | null (p 0.72) |
| NFL | replay review "play was reversed" vs "ruling stands/confirmed" | 80 games, 119 labelled reviews, 20 referees | median 5 | ≤ 0.1 pp/SD (about 1 reversal per game) | untestable; dispersion at chance |
| NHL | coach's challenge (goal interference / offside) | 320 ESPN games: 90 "challenge" stoppages, **no outcome field** | under 1 | goal-level, but rare | no labels |
| NCAAF | replay review | 314 summaries, **0 with officials**, 0 "reversed" plays | — | — | no data |

Severity weighting, BUM's −ln(1 − g), is impossible outside MLB: no sport records the difficulty of a challenged call. A challenge is already a selected "close call", which is the analog of BUM's g < 0.90 set. Here the unweighted overturn share plays the role of CALL on close pitches.

## 4. Methods

All walk-forward and as-of: each game's crew is scored from referee state built only on earlier Pacific dates.

### 4.1 Labels and game table (stage A)
- Officials come from `gameInfo.officials` (names lowercased, letters only).
- From ESPN play text, `retain` = challenge won = call overturned = official error; `charged` = call stood. NBA type ids agree with the text. NCAAB type ids 215/216 are swapped (type 216 "Stands" text reads "(Overturned) … retains its timeout"), so the **text** is the label.
- NBA dedupes `data/raw/grading/espn_nba_*` with `data/raw/nba_v2/summary/*` (454 games, Oct 20 – Dec 27 UTC). After the holdout filter: 447 games, 392 with a resolved challenge, 726 resolved, 474 overturned (65.3%).

### 4.2 Reliability (stage B checks)
- **Dispersion.** chi² of referee overturn counts against the pooled share (refs with n ≥ 10; NCAAB n ≥ 8). One referee's challenges overlap with crewmates', so the null is built by permutation: shuffle outcome labels across challenges and keep every crew's assignment.
- **LOO persistence.** For each game, correlate its value with the crew's mean in all *other* games.

### 4.3 As-of index (stage B/C)
- `acc = p_asof − mean_r[(e_r + 30·p_asof)/(n_r + 30)]`, so positive = overturned less = more accurate.
- z = (acc − μ)/σ, with μ and σ taken over rated games on strictly earlier dates (at least 30).
- K = 30 is deliberately light. The measured reliability supports K in the thousands, which would shrink everything to 0. The light K gives the idea its best chance.

### 4.4 Outcome tests (stage D)
- **Game:** r(z, pts − close) and r(z, |pts − close|), using `e` from CLA-541 `nba_g541`.
- **Legs:** real Kalshi NBA legs Dec 3–25 (CLA-541 `legs541_nba`), favoured side at mid ≥ 0.85. Slope of (hit − mid) on centred z, game- and date-clustered SEs, terciles at ±0.4307, YES and NO separately, a 90c+ subset, cyclic shift of z over date-ordered games (all 72 shifts), halves, influence drops.
- **Walk-forward:** for each of the last 10 dates, fit p' = σ(logit(mid) + c·z) on earlier dates (Newton) and score the date.

## 5. Results

### 5.1 Is official accuracy a stable trait?

| Sport | Labelled calls | Pooled overturn share | Refs tested | chi² obs | Placebo mean ± SD | p (placebo ≥ obs) | LOO r (share) |
|---|---|---|---|---|---|---|---|
| NBA | 726 | 0.653 | 74 (n ≥ 10) | 81.07 | 69.77 ± 13.63 | 0.23 | 0.080 (392 games) |
| NCAAB | 1,235 | 0.601 | 176 (n ≥ 8) | 164.14 | 174.68 ± 18.20 | 0.72 | 0.033 (973 games) |
| NFL | 119 | 0.672 | 16 (n ≥ 3) | 13.87 | ≈ 16 (binomial) | ≈ chance | — |

- **NBA spread.** Observed SD of referee shares is 0.0956 against a binomial 0.0932. The excess, an upper-bound true SD of about 0.021, is within what the permutation null produces. Reliability of the as-of crew index at the December median prior sample (18 challenges per referee) is **about 0.03**.
- **NBA volume.** Errors per game do persist weakly (LOO r 0.105), but that is challenge volume (r 0.093), which coaches and game closeness drive, not referee accuracy.
- **Extreme referees** (n ≥ 10): Scott Foster 13/29 (0.45), Sean Corbin 20/41 (0.49), Che Flores 27/31 (0.87), Pat Fraher 9/10. A spread of this size is what binomial noise at n ≈ 30 produces.

**Reading:** in every labelled sport the measured accuracy spread is no bigger than chance. BUM works in MLB because each umpire sees hundreds of labelled close calls a season. A coach's challenge is about 1.6 labels per NBA game, split across a three-person crew.

### 5.2 Mechanism bound (computed in this run)

- The NBA total residual against the close has SD ≈ 17.4 (mean |e| 13.88 × 1.2533).
- Suppose a 1-SD-worse crew makes Δ extra wrong calls per game, each a ±1 point swing with random sign. That adds variance Δ.
- For a 90% tail: Δp ≈ φ(1.2816)·1.2816·Δ/(2σ²) = **0.037 pp for Δ = 1** and 0.11 pp for Δ = 3.
- Player floors are smaller still, because one call touches about 1 of 10 players.
- The measured true spread is about 0.02 in overturn share, roughly 0.03 errors per game among challenged calls. Even the Δ = 1 case is therefore about 30× generous.

### 5.3 Game-level outcome link (NBA, 308 games with an ESPN close)

| Test | r | Expected sign under accuracy-as-noise |
|---|---|---|
| z vs pts − close | +0.024 | none |
| z vs \|pts − close\| | **+0.027** | **negative** (accurate crews, smaller misses) |

The direct mechanism check is null and has the wrong sign.

### 5.4 Leg test (real Kalshi NBA legs, Dec 3–25, favoured side at mid ≥ 0.85)

| Cell | n legs | Games | Slope pp per SD (SE) | z | Hit | Mid |
|---|---|---|---|---|---|---|
| **85c+ pooled, game-clustered (primary)** | 4,008 | 73 | **+0.63 (0.36)** | **1.74** | 91.44% | 90.56% |
| 85c+ pooled, date-clustered | 4,008 | 15 dates | +0.63 (0.35) | 1.78 | | |
| 90c+ | 2,155 | 73 | +0.38 (0.37) | 1.00 | 93.50% | 93.25% |
| 85c+ YES | 1,156 | 73 | +0.77 (0.88) | 0.87 | 91.00% | 89.63% |
| 85c+ NO | 2,852 | 73 | +0.57 (0.51) | 1.12 | 91.62% | 90.93% |

Hit − mid by tercile: LOW_ACC (z < −0.43) **+0.10 pp** (1,309); MID **+0.55** (1,288); HIGH_ACC (z > 0.43) **+1.92** (1,411).

Robustness:
- **Cyclic-shift placebo** over the 73 date-ordered games: mean −0.01 pp, SD 0.39. 1 of 72 shifts ≥ +0.63 (one-sided 1.4%; placebo z ≈ 1.6).
- **Halves:** Dec 3–10 +0.71 pp (1,532 legs); Dec 11–25 +0.43 (2,476).
- **Influence:** removing the 3 or 5 games with the largest |z·Σ(hit − mid)| leaves +0.51 and +0.70.
- **Other officials indices:** game-level r with CLA-541 whistle volume zv −0.08 and composition zc −0.06, so this is not the volume or direction signal.
- **Walk-forward** (fit on earlier dates, score each of the last 10): Brier at mid **0.075798** → with shift **0.075735** (Δ −0.000063, 3,162 legs). Better on 8 of 10 days. Fitted c path 0.040, 0.051, 0.066, 0.066, 0.040, 0.049, 0.077, 0.071, 0.078, 0.069 logit per SD; c = 0.07 is about +0.59 pp per SD at a 0.91 mid.

**Interpretation.** The sign matches the accuracy story, and the lead is unusually clean for a December officials cell: monotone terciles, same sign in both halves, survives influence drops, fails only 1 placebo shift, mild walk-forward gain.

But three things rule out the BUM mechanism:
1. The index it rides on has reliability about 0.03 and its dispersion is at chance (§5.1). A true accuracy effect would have to be about 30× the observed slope per unit of latent trait.
2. The effect is about 15× the generous variance bound (§5.2).
3. The game-level noise channel it would have to travel through is null with the wrong sign (§5.3).

The most likely explanations are a 73-game coincidence (this is look 5 of about 24 here, in the 17th officials brief) or a proxy: crews with few overturns may be senior crews assigned to national-window games whose props price differently. Neither is a rule. It is logged as **S570-1** (shadow, weight 0).

### 5.5 Ticket, Dabble and dollars

What S570-1 would be worth if it were real, per $5 Kalshi ticket at 250x with one leg moved by +1 SD: the ticket hit probability rises by a factor of 1 + 0.0063/0.91 ≈ 1.007, about **+$0.03 expected value per ticket**. A whole ticket's legs average out across games, so the realistic gain is smaller still. For a 16-leg Dabble slip, the crew z of 16 legs from about 6 games averages toward 0. No slip-construction change is warranted, and no NBA Dabble join was run here (CLA-541: +4.2 ± 3.1 pp/SD on 262 legs for volume, unrelated).

## 6. Mapped to the parlay-leg priorities

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | 85c+ YES slope +0.77 ± 0.88; mechanism ≤ 0.04 pp | none; *PROT stays mandatory, PROT YES 96c+ rule unchanged |
| Right-tail breakouts | accuracy is undirected, so no tail tilt | none |
| Independent extreme tail-total / spread boosters | r(z, \|total − close\|) +0.03, wrong sign; 90% tail bound 0.04 pp | none; NHL booster crew veto unaffected (volume, CLA-341) |
| Dabble 16-leg accuracy | crew z averages out over 16 legs | none; slips stay exactly 16 |
| Combo multiplier efficiency | about +$0.03 per $5 ticket at 250x even if real | none |
| Pre-bet audit | S570-1 log-only tag | add `acc_z`/tier to the audit print, weight 0 |
| Post-mortem | label miss rows with crew acc tier; check whether S570-1 HIGH_ACC legs keep beating mid | log-only |

## 7. Implementable output

### 7.1 Feature definitions (exact)
- `err_g`: count of challenge plays in game g whose lowercase text contains `retain`. `ok_g`: count whose text contains `charged`. Labels come from text only.
- `p_asof(d)`: Σ err / Σ (err + ok) over all games with Pacific date before d.
- `s_r(d)` = (e_r + 30·p_asof)/(n_r + 30) over referee r's games before d.
- `acc_g` = p_asof − mean over the crew of s_r.
- `acc_z_g` = (acc_g − μ_d)/σ_d, with μ_d and σ_d over rated games on dates before d (at least 30 games; otherwise null and flag `CREW_MISSING`).
- `tier`: LOW_ACC if z < −0.4307, HIGH_ACC if z > 0.4307, else MID_ACC.
- `thin_prior`: the least-sampled crew member has fewer than 10 prior labelled challenges.
- Pregame crew: NBA from `research/context/<date>.json` → `games.<key>.officials` (official.nba.com, about 9 AM PT; CLA-148). Score it with the snapshot dated before the slate, never the end state (CLA-238 trap).

### 7.2 Pseudocode
```
for each slate date d:
    state = referee {e, n} from all games with pt_date < d      # no leakage
    p = sum e / sum n
    for each pregame game g on d with officials from context snapshot:
        acc = p - mean(((state[r].e + 30p)/(state[r].n + 30)) for r in crew(g))
        z = (acc - mu_prior)/sd_prior
        emit game row cla570.crew_accuracy.game.v1
    for each candidate leg on g:
        emit leg row cla570.crew_accuracy.leg.v1 with acc_z, tier, weight 0, shadow_logit_shift 0
```
Prototype: `CLA-570_scripts/cla570_crew_accuracy_shadow.py` (stages A–D and the forward monitor `pooled_slope`; **not executed**; the jq in the README is the reference, and parity goldens are in the README).

### 7.3 Shadow output schema
- Game: `{schema: "cla570.crew_accuracy.game.v1", gid, pd, acc_z, nmin, e}`. Written: `shadow_cla570_games.jsonl`, 411 rows; `e` is null on games without an ESPN close.
- Leg: `{schema: "cla570.crew_accuracy.leg.v1", gid, d, mk, side, thr, player, mid, ask, hit, acc_z, nmin, tier, shadow_logit_shift: 0, weight: 0, thin_prior, flag}`. The source rows (8,899 legs with z) are `join570.jsonl` `.L[]`. The runner refused the projection redirect, so generate the file with the port.

## 8. Promotion criteria (pre-registered for S570-1)

All gates must pass, on data after this report. Dec 27+ stays sealed until the holdout policy allows it, so use it only as the single untouched holdout, opened once.

| Gate | Test | Threshold |
|---|---|---|
| G0 trait | NBA permutation dispersion on all labelled challenges to date | p ≤ 0.05; otherwise the index has no latent and S570-1 is retired regardless of G2 |
| G1 mechanism | r(acc_z, \|pts − close\|) on forward games | negative, z ≤ −2 |
| G2 leg effect (primary, one-sided) | pooled 85c+ favoured-side slope of (hit − mid) on acc_z, game-clustered | forward t ≥ 3.0, same sign |
| G3 placebo | cyclic shift over forward games | observed above 99% of shifts |
| G4 walk-forward | logit shift c fitted only on earlier dates | Brier below the mid on at least 70% of forward dates, pooled Δ < 0 |
| G5 confounds | partial slope controlling crew-chief seniority (years), national-TV flag, CLA-541 zv/zc | slope retains at least 70% of size |
| G6 multiple testing | count this brief's about 24 looks plus all officials briefs in the ledger | Holm-adjusted p ≤ 0.05 |

**Power.** At +0.63 pp/SD with SE 0.36 on 4,008 legs, t = 3 needs about **11,900** 85c+ legs, roughly 44 more NBA slate-days at the December rate. Expect failure: G0 and G1 are already failing. **Retire S570-1** if forward t < 1 after 6,000 new legs, or on 2027-03-01, whichever comes first.

**If every gate passed,** the most it could earn is an additive logit shift of at most 0.07·z on NBA 85c+ legs, printed in the pre-bet audit, and only after Blaine signs off. It would never be a veto, a rung change, a stake change or a Dabble side pick.

## 9. Failure modes and traps found

1. **ESPN NCAAB challenge type ids are swapped** (215 ↔ 216 relative to the text). Any type-id counter reverses the NCAAB label. Use the `retain` / `charged` text.
2. **Shared-crew chi² needs a permutation null.** The naive binomial reference (df ≈ 74) overstates the expected chi². The permutation mean is 69.8, so the naive check makes NBA look *less* dispersed than chance. Use the permutation.
3. **Challenge volume ≠ accuracy.** Errors per game persist (r 0.10) only because challenges per game persist (r 0.09), and coaches and closeness drive those. Use the overturn share.
4. **Two sides of a rung.** A side-agnostic accuracy tag scored on both sides returns 0 by construction (CLA-478). The 85c+ filter keeps one side.
5. **Runner:** a jq projection containing `<` or `if` together with a `>` redirect was refused four times, while the same filter without a redirect ran. Plan shadow-file writes as simple projections.

## 10. Looks ledger (this brief)

| Block | Looks |
|---|---|
| Dispersion: NBA, NCAAB, NFL | 3 |
| LOO persistence: NBA ×3, NCAAB ×2 | 5 |
| Game-level r (e, \|e\|) | 2 |
| Leg cells: 85 game/date, 90, YES, NO, 3 terciles | 8 |
| Placebo, halves ×2, zv/zc r ×2 | 5 |
| Walk-forward, influence ×2 | 3 |
| **Total** | **about 26** |

0 promotions. 1 shadow lead (S570-1). Families closed: cross-sport official accuracy (NBA, NCAAB, NFL) for pre-bet leg selection. NHL and NCAAF have no labels.

## 11. Sources

- ESPN summaries: `data/raw/grading/espn_{nba,nfl,nhl}_*.json`, `data/raw/nba_v2/summary/*.json`, `data/cbb/summaries/*.json`, `data/raw/cfb/summary/*.json`.
- Earlier extracts: `CLA-541_scripts/nba_g541.jsonl` (`e`, zv, zc) and `legs541_nba.jsonl` (real Kalshi NBA legs).
- Thread summary: `research/discovery/reddit_alpha/catalog.md` §1.
- Earlier BUM work: CLA-095, 199, 289, 355, 387, 449, 478. Officials cross-sport: CLA-519, 527, 541.
