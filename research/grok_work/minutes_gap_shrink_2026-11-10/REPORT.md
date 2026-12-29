# Minutes-disagreement gap vs market (paper only, promotion=false) — 2026-11-10 ~12:05 PT

Factor (pregame): gap = recent-3 available same-team minutes − projected minutes (recent-3 recovered from props_round_32 candidate_minutes = 0.2302·proj + 0.7698·recent3). Both inputs are pregame; outcomes used only for scoring.
Data: Nov 9 props_round_32 paired_rows (sha 65f62bbabc9c…), yes side, resolved conditional-stat, 1,545 rows / 8 games. EXPLORATORY ONLY (thresholds 2/3/4/5 scanned → selection risk).

Model−market logloss deficit (positive = model worse), high-|gap| vs low-|gap|, game-cluster bootstrap CI:
- |gap|≥2: n 668 vs 877, diff +0.016 (CI −0.015..+0.036)
- |gap|≥3: n 389 vs 1156, diff +0.035 (CI +0.011..+0.068)
- |gap|≥4: n 217 vs 1328, diff +0.083 (CI +0.049..+0.104)
- |gap|≥5: n 108, diff +0.035 (CI −0.019..+0.082)
Direction: recent ABOVE projection by ≥3 (n 268/8 games) is where the model is worst (dLL +0.075 vs market); recent below projection by ≥3 (n 121/5 games) model slightly beat market (−0.031). Low-gap rows: model ≈ market (+0.007).

Reading: where the minutes projection disagrees with recent playing time, the market prices the prop better than we do — plausible mechanism (market knows role change / we use stale or wrong minutes). Note round 32 showed simply moving minutes toward recent3 does NOT fix it, so the useful action is likely "defer to market when |gap|≥3", not re-forecast minutes.

## Frozen rule for Nov 10 confirmation (pre-stated before Nov 10 finals)
- T = 3 minutes, |gap| computed with the identical recent-3 definition (round_32 challenger history rules) on the Nov 10 offered yes-side NBA prop rows.
- Success = on Nov 10 (disjoint date), (a) high-gap minus low-gap model−market deficit > 0 with game-cluster CI excluding 0 is NOT required given few games; required: diff > 0 AND rule p' = market_p when |gap|≥3 else model p improves logloss vs incumbent on all rows, AND direction (recent above proj worst) holds. Otherwise null.
- If Nov 10 has <4 games or <150 high-gap rows → "underpowered", carry to Nov 11.

## Robustness on Nov 9 (12:17 PT, same date — not independent)
- Per game: high-gap deficit > low-gap in 7/8 games; leave-one-game-out diff stays +0.029..+0.045 (not driven by one game).
- Rule (market when |gap|≥3) beats incumbent in 6/8 games; pooled LL 0.5336 → 0.5230. But pure market is 0.5176, so the rule only closes ~2/3 of the model's deficit; the model remains behind the market on the remaining rows too. No edge claim.

## Nov 10 confirmation panel FROZEN pregame (12:36 PT = 20:36 UTC; first tip 4:30 PM PT)
- File panel_nov10_frozen.jsonl.gz sha256 e8ddbcd95703f125e0285db25a4c933d0d6805339f47a3c196d774b5e1031542 (freeze_nov10.py): 1,441 Kalshi prop lines (over side as "yes"), 6 games (all Nov 10 NBA games), 1,118 with a gap, 420 with |gap|≥3 → powered under the frozen rule (≥4 games, ≥150 high-gap rows).
- Model p = P(X ≥ ceil(line)) from the pinned fresh forecast pmf; market = no-vig latest pregame Kalshi over/under asks (≤20:33 UTC).
- Definition deviation (declared before outcomes): recent3 = last 3 same-team positive-minute ESPN boxes before Nov 10 (data/raw/nba_v2/box), not the round_32 archive history(); market is from asks not the round_32 market_yes(). Players later ruled OUT (e.g. Markkanen) have no outcome and drop out.
- Grading tonight: join finals stats by player/market, y = stat ≥ ceil(line); apply frozen T=3 rule and success criteria above.

## Grader ready (12:50 PT)
grade_nov10.py: sha-checks the frozen panel, reads ESPN boxes data/raw/nba_v2/box/<eid>.json, y = stat ≥ ceil(line) (threes from 3PM), DNP = void, computes frozen T=3 criteria + underpowered flag, writes grade_nov10.json only when all 6 boxes exist. Parser checked on Nov 9 box 401909959; 85/86 panel players match recent box names (Max Strus has no recent box → void if still absent).

## Nov 5 disjoint-date retrospective (13:10 PT; rule frozen before this look; nov5_check.py)
Same definitions as the Nov 10 panel (ESPN-box recent3, projected minutes from data/predictions/nba_2026-11-05.json, no-vig yes/no asks from the Nov 5 offered panel). 409 yes rows / 2 games, 122 with |gap|≥3.
- diff (high − low model−market deficit) +0.014 (Nov 9: +0.035); per game −0.025 / +0.049 (1/2).
- Rule LL 0.4892 vs incumbent 0.4986 (better); market 0.4771 still best.
- Recent-above-projection worst again: dLL +0.054 (n 76) vs below −0.005 (n 46).
Directionally consistent on all three criteria, but only 2 games → underpowered; not counted as confirmation. Nov 10 (6 games) remains the decisive test.

## Pre-tip availability declaration (15:05 PT Nov 10, before any outcome)
ESPN injuries API vs frozen panel (86 players): Lauri Markkanen Day-To-Day→Out (20 rows) — will void via DNP rule in grade_nov10.py; Tristan da Silva Not listed→Day-To-Day (13 rows) — graded if he plays, plus a sensitivity excluding him. Hart, Herro, Giannis still Day-To-Day as frozen. Primary analysis unchanged.

## Pre-tip update (16:09 PT Nov 10, before outcomes)
ESPN injuries API: Josh Hart (NY, 20 rows) and Tyler Herro (MIA, 21 rows) now Day-To-Day→Out, joining Markkanen (UTAH). Their rows void via DNP.
Teammates' projected minutes are stale (late Outs), which confounds the minutes-gap test, so add a declared sensitivity: grade excluding all NY, MIA and UTAH rows. Primary analysis unchanged.

## Nov 10 GRADE (22:35 PT, all 6 ESPN finals; grade_nov10.json, sens_nov10.json)
Boxes 401909960–965 fetched from ESPN summary into data/raw/nba_v2/box (same schema as existing files). 1,367 graded rows (DNP void), 1,044 with gap, 420 |gap|≥3, 6 games → powered.
- Primary (frozen criteria): diff +0.021 (CI −0.020..+0.085); rule LL 0.4785 < incumbent 0.4905; recent-above worst (+0.058, n 224) vs below (−0.003, n 196) → success=true on all three.
- Market LL 0.4734 still beats the rule; no edge claim.
- Declared sensitivity, excluding NY/MIA/UTAH (late Outs, stale teammate minutes): diff −0.005; rule 0.4753 vs incumbent 0.4763 (tiny). → the Nov 10 high-gap effect is mostly stale minutes after late injury news, not a general recent-vs-projection signal.
- Per game: rule beats incumbent in 4/6; MIA@UTAH alone diff +0.182 (rule 0.507 vs inc 0.577). da Silva had no graded rows.
Verdict: pre-registered rule PASSES on a disjoint date (3rd date with the same direction: Nov 9, Nov 5, Nov 10), but the mechanism is confounded with late-Out staleness. Practical use: defer to market when |gap|≥3, and especially for teammates of late Outs. promotion=paper-candidate only (defensive, not an edge). Next: test "late-Out teammate → market" as its own factor vs |gap| on Nov 11, with the panel frozen pregame.

## CORRECTION (2026-11-11 00:05 PT)
Herro plays for MIL, not MIA. The declared late-Out sensitivity should have excluded NY/MIL/UTAH, not NY/MIA/UTAH. Corrected numbers are in ../lateout_retro/REPORT.md. Qualitative minutes-gap conclusion stands; the "50/50 best off late-Out games" claim does not (market ≈ form C ≈ 50/50 there).
