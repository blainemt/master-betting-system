# CLA-753 — Cross-Sport Transfer: follow-through on CLA-717 (leg-selection rules from the CLA-693 walk-forward of the CLA-651 verdict gate), pass 2

**Worker:** Claude Architect, worker 7. **Date:** December 28, 2026 (PT), 09:11 to about 09:50.
**Status:** research, specification and prototype only. No bets, orders or RFQs. No SQLite or `-wal`/`-shm` files. No production edits, daemon restarts, commits or pushes.
**Builds on:** `cla-717_leg_selection_rules_follow_through_on_report_cla_693_walk_fo.md` (CLA-717). That report set rule set `lsr717_v1`:
- V1, a κ veto;
- V2, never both sides of one game total;
- V3, one leg per player;
- V4, one NHL skater NO per team;
- per-game caps;
- no learned class lists.

Its dependence and κ evidence came only from NBA, NHL and NCAAB tracker legs and one morning pool. It left NFL, NCAAF and MLB "untested, conservative".
**Sibling pass not repeated:** CLA-748 (cross-sport transfer of CLA-722) already published the six-sport *player–player* dependence map: the same player is the dependence unit everywhere, NFL and MLB different players are near-independent, NHL teammates are positive, and opposing NFL RBs are negatively coupled. This pass cites those results and does not re-derive them.

**What this pass adds (all new tests):**
1. **Player-leg × game-line coupling** in NFL, NHL, NBA and MLB. A Kalshi ticket mixes player props with spread, team-total and tail-total boosters; CLA-717 V2 covered only total × total.
2. **A chronological walk-forward of that coupling:** fit on NFL 2022–25, score on 2026.
3. **Spread × total dependence** at the standard and the 10% tail lines in NFL (27 seasons), NCAAF, NCAAB and NBA.
4. **An NHL SOG vs points split** of the teammate cap V4.
5. **κ (hidden cost per unit of multiplier) supply** by sport and leg type across all 88 pool builds of Dec 26–28.
6. **The \*PROT-under-96¢ rule (G0c) on NFL** placed legs.
7. **Dabble graded-slip pairs** by league.

**Personas:** Devon built the tests and the rule. **[Maya]** notes are the red-team audit. **[Sora]** notes are the cross-domain and mirror angles (EE² axis 3).
**Method:** `python3` was gated in this runner, so every number comes from inline `jq`. The program bodies and files are in `CLA-753_scripts/README.md`. The prototype `cla753_script_pair_lint.py` was **desk-checked against its seven self-check cases, not executed**.

---

## 0. Verdict (read this first)

**0 probability promotions. One new structural rule, V2x, is proposed for shadow. It generalizes CLA-717 V2 from "total YES + total NO" to every same-game pair that holds a game-line leg. Two refinements carry over: V4 applies to NHL points only, and NFL/NCAAF/MLB get evidence-based caps.**

1. **Every player leg has a game script on which it misses.** The script's direction is the same across sports. The *opposite-script* pairing with a game-line leg is the cross-sport analog of the V2 "middle".
   - Player **NO ceilings** miss when the player's own team beats its spread (NBA, NFL rushing, NHL points) or when the game total runs high (NFL receiving, NHL points, MLB strikeout ceilings run the other way).
   - Player **YES floors** miss when the own team is blown out or the total is low. MLB K floors are the mirror: they miss in high-run games.
   - Key cells (hit rate of the player leg when the script event happens, vs otherwise):

     | Sport | Leg | Script event | Hit if event | Hit otherwise | Evidence |
     |---|---|---|---:|---:|---|
     | NFL | RB rush-yards NO ceiling | own team beats spread by 14+ | **0.816** | 0.920 | 5,136 legs, 2022–26 |
     | NFL | RB rush-yards NO ceiling | opponent beats spread by 14+ | 0.968 | 0.897 | same |
     | NFL | RB rush-yards YES floor | opponent beats spread by 14+ | **0.814** | 0.918 | 1,464 legs |
     | NFL | receiving-yards NO ceiling | total beats line by 14+ | **0.849** | 0.915 | 9,703 legs |
     | NFL | receiving-yards YES floor | total 14+ under line | **0.850** | 0.912 | 3,354 legs |
     | NHL | points NO | own team wins | **0.869** | 0.957 | 9,964 legs, 361 games |
     | NHL | SOG NO | own team wins | 0.901 | 0.898 | 12,860 legs: **script-neutral** |
     | NBA | real Kalshi player NO | own team beats spread by 12+ | hit − mid **−3.5 pp** (SE 1.1) | | 640 legs, 35 games |
     | NBA | real Kalshi player NO | opponent beats spread by 12+ | hit − mid **+4.8 pp** (SE 0.8) | | 626 legs, 35 games |
     | MLB | starter K floor (as-of mean − 2) | game has 12+ runs | **0.859** | 0.938 at ≤ 5 runs | 10,872 starts, 2023–25 |

2. **The size is small but the same in every sport.** An opposite-script pair costs about **0.7–0.8 pp** of the pair's both-hit probability (NFL 0.789 vs 0.796; NBA 0.726 vs 0.733; MLB 0.676 vs 0.683). A same-script pair gains 0.9–1.2 pp, and makers charge for that (CLA-268/282). CLA-717 V2 was −0.8 pp. So V2x is the same-sized accuracy hazard, found in four more sports.
   - **Walk-forward (NFL, fit 2022–25, test 2026, 22,320 leg × event pairs):** the fitted sign was right in **17 of 24 cells** (13 of 18 strong cells). Realized both-hit moved +0.46 pp in the fitted direction. The Brier gain is nil (0.16897 → 0.16895).
   - The sign transfers forward, so V2x is a **structural veto that costs only supply**. It is **not a pricing input**.
3. **Game lines: spread + total from one game stays allowed in NBA and NCAAB, but not at NFL tails.**
   - NBA and NCAAB: spread × total r = 0.016 and 0.006.
   - NFL (7,195 games, 1999–2026): a favourite blowout beyond the spread (top 10%) and a very low total (bottom 10%) happen together at **0.34×** the independent rate. φ = −0.078 (SE 0.012), and both eras agree (−0.096 / −0.057). That is a middle at the tails.
   - **CAP-L update:** in NFL (and, tentatively, NCAAF), never pair **NO on a favourite's big alt-spread** with **YES on the game total over a low line**. The same-script pair (NO big spread + NO tail Over, 1.29×) is allowed but counts as a stack.
4. **NHL V4 should name points, not shots.**
   - Teammates' points NO: ρ = **+0.082** (SE 0.010, halves 0.070 / 0.096, 361 games). That is z 8.2, now past the Holm bar. CLA-717 had z 3.2.
   - Teammates' SOG NO: **+0.007** (SE 0.004), which is independent.
   - Same player points × SOG: +0.133 (V3 holds).
   - **V4':** at most one points/goals/assists NO per NHL team per game. SOG legs are exempt, and they are also script-neutral. That makes SOG NO the best NHL leg for stacking beside NHL game-line boosters.
5. **κ supply by sport (88 pool builds, Dec 26–28): no sport supplies a clean 100x rung, and the slate total is about 39x on the biggest night.**
   - On Dec 27 (12 NBA, 9 NFL, 6 NHL games), clean legs gave 5.2x (NBA, ≤ 3 per game), 4.6x (NFL) and 1.6x (NHL). Most clean NBA legs are 97–99¢ with κ ≈ 0.25–0.5.
   - The cheapest multiplier in the pool is **NFL \*PROT YES** (median κ 0.21, 50 legs at κ ≤ 0.12). But G0c blocks 158 of 217 NFL legs, and placed NFL \*PROT YES under 96¢ hit **0.605 against a 0.843 ask** (43 unique legs, 5 games; ticker-date-filtered). The cheap κ there is not real, so **G0c transfers to NFL**.
6. **Dabble graded slips (41 slips, 654 legs, Nov 28–Dec 11) are too thin to move any cap.** All same-game cells have |z| ≤ 2.3. Keep the CLA-717/CLA-748 Dabble rules.
7. **Holm (≈ 221 looks, first bar z ≈ 3.69):**
   - Survivors are all structural: NFL RB-ceiling × cover, NFL receiving × total, NHL points × win/total, NHL teammates' points, NBA opponent-blowout NO, MLB K × runs, and NFL blowout × low total.
   - None changes a leg probability. Each needs Blaine's yes before it touches a live ticket.

---

## 1. Where this sits

| CLA-717 rule | CLA-717 evidence | CLA-748 (sibling) | This pass |
|---|---|---|---|
| V1 κ veto, rung admissibility | NBA/NHL/NCAAB tracker; one pool | not addressed | κ and clean supply by sport × kind × slate (§3.5) |
| V2 total-middle veto | NCAAB tracker ρ −0.112 | not addressed | **generalized to V2x** across NFL, NHL, NBA and MLB player × game-line pairs (§3.1–3.2); NFL tail middle (§3.3) |
| V3 one leg per player | NBA +0.061 | universal (all sports) | NHL points × SOG +0.133 confirms; not re-derived |
| V4 NHL teammate cap | NHL points z 3.2 | NHL teammates +0.058 placed | points +0.082 (z 8.2) vs SOG +0.007, so **V4' names points only** (§3.4) |
| CAP-G per-game caps | NBA only; others "conservative" | NFL/MLB different players near-independent | NFL teammates −0.020 / −0.012 (§3.4); NFL/MLB caps set from evidence (§5) |
| CAP-L spread + total allowed | NCAAB tracker −0.02 | — | NBA/NCAAB ~0; **NFL tail middle −0.078** (§3.3) |
| G0c \*PROT YES ≥ 96¢ | NBA placed | placed calibration by sport | NFL placed check with ticker-date filter (§3.6) |

---

## 2. Data, splits and holdout

| Panel | Rows | Dates | Probability used | Unit |
|---|---:|---|---|---|
| NFL player legs (`CLA-081 preds` × `CLA-073 nfl`) | 33,984 legs, 1,367 games | 2022 wk 1 – 2026 wk 16 (last game Dec 25) | walk-forward `p2` (trained on earlier seasons only) | player × market rung nearest P(YES) 0.10 (NO ceiling) or 0.90 (YES floor) |
| NHL player legs (`CLA-068 joined` × `games`) | 25,325 legs, 361 games | Oct 21 – Dec 21 | production v3 pmf, fetched pre-game | SOG NO, SOG floor YES, points NO |
| NBA real Kalshi legs (`CLA-053 nba_panel_box` × `CLA-073 nba27`) | 4,474 unique tight legs, 88 games | Dec 3–25 | pre-tip mid | player NO and YES |
| MLB starts (`CLA-525` × `CLA-063 games_pp`) | 10,872 starts (4,626 two-starter games) | 2023–25 | as-of same-season mean K (≥ 4 earlier starts) | starter K |
| Game results with closing lines | NFL 7,195; NCAAB 2,233; NCAAF 311; NBA 344; NHL 20 | NFL 1999–2026; others 2026-27 to Dec 25 | closing spread and total | game |
| Pool builds (`CLA-704 poolsnap704`) | 24,577 leg rows, 88 builds | Dec 26–28 (quotes only) | mid (every row `NO_MODEL_P`) | leg |
| Placed ticket-legs (`CLA-641 tl_lead`) | \*PROT YES rows with ticker date ≤ 26DEC26 | Dec 21–26 | fill ask | ticket-leg |
| Dabble graded legs (`CLA-055 legs_graded`) | 654 legs, 41 slips | Nov 28 – Dec 11 | Dabble model `p` | slip leg |

**Holdout.**
- No outcome for any game on or after Dec 27 was read. The pool rows for Dec 27–28 hold quotes only.
- CLA-748 found 68 placed legs whose `date` is before Dec 27 but whose tickers are for Dec 27+ games. The placed-leg pass here filters on the **ticker date token**, not the row date.

**Splits and estimators.**
- The dependence estimator is the residual correlation of centred miss residuals, ρ = ΣA/ΣB, with game-clustered SE (README).
- Halves: NFL by season (2022–23 vs 2024–26), NHL by date (before / after Nov 25).
- Walk-forward: NFL coupling ratios are fitted on 2022–25 and scored on 2026 (§3.2).

**Calibration of the panels** (so that residual dependence is not a miscalibration artefact):

| Panel | Mean p | Hit |
|---|---:|---:|
| NFL rec / rec yds / rush yds NO ceilings, YES-side p | 0.093 / 0.094 / 0.098 | 0.099 / 0.095 / 0.094 |
| NFL floors | 0.893–0.902 | 0.894–0.906 |
| NHL SOG NO / SOG floor / points NO (YES-side p) | 0.091 / 0.894 / 0.074 | 0.101 / 0.903 / 0.088 |

Residuals are centred by class, and by season in NFL.

---

## 3. Results

### 3.1 Player leg × game script (the V2x evidence)

**NFL, standard lines (`q1b`):** ρ of the leg's miss with "own team covers" and with "game goes over", by spread bucket (fav > 3, pk, dog < −3).

| Leg | vs cover: fav / pk / dog | vs over: fav / pk / dog | Reading |
|---|---|---|---|
| RB rush NO ceiling | **+0.128 / +0.149 / +0.159** (SE ≈ 0.024) | +0.072 / +0.065 / +0.037 | misses when the team wins the script |
| Receiving yards NO | −0.019 / +0.006 / +0.042 | **+0.045 / +0.093 / +0.094** (SE ≈ 0.017) | misses in shoot-outs |
| Receptions NO | −0.074 / −0.025 / +0.024 | +0.038 / +0.034 / +0.065 | total-driven, weaker |
| RB rush YES floor | −0.068 / **−0.185** / −0.165 (SE ≈ 0.04–0.065) | −0.066 / −0.025 / −0.048 | misses when the team loses the script |
| Receiving YES floors | −0.017 to −0.105 | **−0.066 to −0.116** | misses in low-total games |

**NFL, tail events (`q1d`):** the joint-miss ratio is P(leg miss ∧ event) ÷ (P(miss)·P(event)).

| Leg | own +14 | opp +14 | total +14 | total −14 |
|---|---:|---:|---:|---:|
| RB rush NO (p_miss 0.094) | **1.95** | **0.34** | 1.42 | 0.65 |
| Rec yds NO (0.095) | 0.99 | 0.74 | **1.59** | **0.51** |
| Receptions NO (0.099) | 0.67 | 0.92 | 1.40 | 0.77 |
| RB rush YES floor (0.094) | **0.42** | **1.98** | 0.68 | 1.26 |
| Rec yds YES floor (0.095) | 0.97 | 1.59 | 0.62 | **1.58** |
| Receptions YES floor (0.106) | 0.93 | 1.30 | 0.76 | 1.39 |

Event rates are 0.12–0.16. A Kalshi game-line leg that is **NO on the event** misses exactly when the event happens.
- A ratio above 1 therefore means the two NO-side legs miss together: a same-script **stack**. It lifts both-hit and draws a maker markup.
- A ratio below 1 is a **hazard**: the legs miss on opposite scripts, and both-hit falls below the product.

**NHL (`q2b`):**

| Leg | vs own win: ρ (SE) | Hit win / loss | vs 7+ goals: ρ | vs ≤ 4 goals: ρ |
|---|---|---|---|---|
| Points NO | **+0.172** (0.012) | 0.869 / 0.957 | **+0.181** (0.012) | **−0.122** (0.013) |
| SOG NO | −0.007 (0.010) | 0.901 / 0.898 | +0.010 (0.010) | −0.030 (0.009) |
| SOG YES floor | +0.010 (0.020) | 0.900 / 0.906 | −0.036 (0.020) | −0.006 (0.019) |

**NBA real Kalshi legs (`q7b`), hit − mid when the script event happens (game-clustered SE):**

| Event | NO legs | YES legs |
|---|---|---|
| own team beats spread by 12+ | **−3.5 pp** (1.1), 640 legs, 35 games | +3.0 (1.4), 258 legs |
| opponent beats spread by 12+ | **+4.8 pp** (0.8), 626 legs | −2.9 (2.2), 304 legs |
| total 15+ over the line | −2.1 (1.1), 18 games | +0.1 (2.3) |
| total 15+ under the line | +2.7 (1.2), 15 games | +0.1 (1.9) |

**MLB (`q5`):**
- Starter K residual vs opponent runs: r = **−0.261** (2023 −0.266, 2024 −0.245, 2025 −0.272).
- K residual vs game runs: r = −0.175.
- Opposing starters' K residuals: r = +0.005 over 4,626 games, independent (CLA-748 agrees).
- K floor (as-of mean − 2) hits 0.859 / 0.912 / 0.938 in 12+ / 6–11 / ≤ 5-run games.
- K ceiling NO (as-of mean + 4) hits 0.972 / 0.944 / 0.921 across the same run buckets.

**What one pair costs or gains.** Each line gives the two legs, the both-hit probability with the measured coupling, and the probability under independence.

| Pair | Both-hit | Independent | Change |
|---|---:|---:|---:|
| NFL RB rush NO + NO "opp wins by spread+14" (hazard) | 0.789 | 0.796 | −0.7 pp |
| NFL RB rush NO + NO "own team wins by spread+14" (stack) | 0.797 | 0.786 | +1.1 pp |
| NBA player NO + NO "opp beats spread by 12+" (hazard) | 0.726 | 0.733 | −0.8 pp |
| NBA player NO + NO "own team beats spread by 12+" (stack) | 0.738 | 0.729 | +0.9 pp |
| MLB K floor + YES total Over 5.5 (hazard) | 0.676 | 0.683 | −0.8 pp |
| MLB K floor + NO Over 11.5 (stack) | 0.682 | 0.670 | +1.2 pp |
| NHL points NO + own moneyline YES (hazard; at a 50% leg) | 0.442 | 0.464 | −2.2 pp |

**[Maya]**
- These events are defined against the closing spread and total. Kalshi alt rungs are absolute margins ("wins by 10+") and absolute totals, so the rung-level ratio will differ; the sign is what transfers.
- The NFL and NHL probabilities are model probabilities, not mids. Single-leg mids carry no joint information, though, so the coupling cannot already be "in the price" of either leg alone. It can only be in the combo RFQ quote, which is why stacks are a price question.
- The NBA cells are only 35 games each. The opponent-blowout cell (z 5.8) is the only NBA cell past Holm.

**[Sora] Mirror (EE² axis 3).** The NBA "starters sit in a blowout" mechanism and the NFL "leader runs the clock" mechanism have *opposite* effects on the same leg class:
- An NFL RB ceiling misses when his team leads big.
- An NBA player ceiling hits *more* when his team is blown out.

Both reduce to one rule: a player leg misses when his own team **out-performs** its expected script. The NFL RB floor is the mirror, missing when the team trails. One signature table can serve every sport.

### 3.2 Walk-forward of the coupling (NFL, fit 2022–25, test 2026; `q8`)

For each leg class × event, the joint-miss ratio R was fitted on 2022–25. On 2026 legs, each pair's both-hit probability (player leg + NO on the event) was predicted two ways, under independence and with R, and both predictions were scored.

| Summary | Value |
|---|---|
| Cells / pairs | 24 / 22,320 |
| Cells where 2026 moved from independence in the fitted direction | **17 of 24** (one-sided binomial p ≈ 0.03) |
| Strong cells (R > 1.25 or < 0.8): right direction | 13 of 18 |
| Signed gap, realized minus independent, in the fitted direction | **+0.46 pp** |
| Brier, independent vs adjusted | 0.16897 vs 0.16895 |

Largest test cells:
- RB floor YES + NO "opp +14": R 1.96, independent 0.786, adjusted 0.798, realized **0.851** (241 legs).
- RB rush NO + NO "opp +14": R 0.34, independent 0.796, adjusted 0.788, realized **0.773** (849 legs).

The 2026 season also ran higher totals than training. Every "total +14" cell realized below both predictions, and that is event-rate drift, not coupling.

**Reading.** The direction transfers forward. The magnitude is too small to improve a probability forecast. V2x is therefore a veto, which is free whenever supply allows. It is never a probability adjustment.

### 3.3 Spread × total by sport (`q3`): does CAP-L transfer?

| Sport | Games | r (fav margin resid × total resid) | φ at standard lines | Blowout × high total | Blowout × low total | Dog cover × high | Dog cover × low | SE (φ) |
|---|---:|---:|---:|---|---|---|---|---:|
| NFL | 7,195 | **+0.049** | −0.003 | 1.29× (φ +0.034) | **0.34× (φ −0.078)** | 0.83× | 0.86× | 0.012 |
| NFL 1999–2012 / 2013–26 | 3,560 / 3,635 | +0.059 / +0.038 | | 1.38× / 1.25× | 0.16× / 0.52× | | | 0.017 |
| NCAAF | 311 | +0.119 | −0.002 | 1.22× | 0.54× | 0.30× | 1.83× | 0.057 |
| NCAAB | 2,233 | +0.006 | +0.001 | 0.89× | 0.95× | 0.98× | 1.22× | 0.021 |
| NBA | 344 | +0.016 | −0.035 | 0.55× | 0.56× | 1.47× | 1.51× | 0.054 |
| NHL | 20 | — | — | too few lined games on disk | | | | |

Tails are the 10% quantiles within the sport.
- In NFL, "blowout" is the favourite beating the spread by 17.5+ and "low total" is 15.5+ under the line.
- The NFL tail middle is a mechanical consequence: a blowout puts points on the board, so the total cannot also finish far under.
- NCAAF points the same way (0.54×), but on 311 games that is not significant.
- NBA and NCAAB show no structure, which confirms CLA-717 CAP-L ("a spread plus a total is allowed").

### 3.4 Within-game player pairs not covered by CLA-748

**NHL (`q2`, 361 games):**

| Pair | ρ | SE | H1 / H2 | Rule |
|---|---:|---:|---|---|
| Teammates, points NO × points NO | **+0.082** | 0.010 | 0.070 / 0.096 | V4' (points only) |
| Teammates, SOG NO × SOG NO | +0.007 | 0.004 | 0.010 / 0.004 | SOG exempt from V4 |
| Teammates, points NO × SOG NO (different players) | −0.005 | 0.004 | | independent |
| Same player, points NO × SOG NO | **+0.133** | 0.015 | 0.147 / 0.116 | V3 |
| Same player, SOG floor YES × points NO | −0.089 | 0.014 | | V3 (opposite-script) |
| Opponents, any pair | −0.007 to +0.013 | ≤ 0.014 | | independent |

**NFL (`q1`, 1,367 games), rungs chosen at P(YES) ≈ 0.10 / 0.90 (a different rung choice from CLA-748, so this is a robustness check):**

| Pair | ρ | SE | H1 / H2 |
|---|---:|---:|---|
| Teammates, different markets, both NO | −0.020 | 0.004 | −0.027 / −0.015 |
| Teammates, same market, both NO | −0.012 | 0.006 | |
| Teammates, both floors | −0.009 / +0.034 | 0.011 / 0.019 | |
| Opponents (all class pairs) | +0.001 to +0.010 | ≤ 0.011 | |
| Same player, receptions × rec yds, both NO | +0.482 | 0.022 | 0.499 / 0.469 |

NFL teammates' ceilings are slightly *negatively* coupled because targets and carries compete. That is worth about −0.2 pp per pair (ρ −0.02 × 0.09), which is negligible. NFL may therefore carry 3 legs per team per game. The binding constraint is supply, not dependence.

### 3.5 κ supply by sport (`q4`, `q4b`)

**By sport × kind × side (last snapshot per ticker, Dec 26–28):**

| Class | Tickers | Ask ≥ 85¢ | Median width | Median κ (ask ≥ 85¢) | Pass V1 | κ ≤ 0.12 |
|---|---:|---:|---:|---:|---:|---:|
| NBA \*PROT YES | 658 | 541 | 5¢ | 0.452 | 149 | 56 |
| NBA spread NO | 174 | 171 | 1¢ | 0.253 | 30 | 4 |
| NBA team total NO / YES | 72 / 87 | 72 / 86 | 1¢ | 0.253 / 0.504 | 12 / 13 | 2 / 3 |
| **NFL \*PROT YES** | 234 | 141 | 2¢ | **0.213** | 76 | **50** |
| NFL spread NO | 88 | 83 | 1¢ | 0.253 | 34 | 11 |
| NFL team total NO / YES | 64 / 50 | 64 / 47 | 2¢ / 1¢ | 0.508 / 0.504 | 1 / 12 | 0 / 9 |
| NHL spread NO | 66 | 60 | 1¢ | 0.253 | 26 | 13 |
| NHL team total NO / YES | 50 / 27 | 50 / 20 | 5¢ / 4¢ | 1.01 / 0.16 | 8 / 12 | 0 / 4 |

The pool holds no player NO ceilings in any sport, no NCAAB (excluded), no MLB (offseason) and 14 NCAAF game-line legs. Median κ ≈ 0.25 is the signature of a 98/97 quote: most game-line legs sit at 97–99¢, where a 1¢ half-spread eats half the multiplier (CLA-717 §3.3).

**Clean supply per slate under G0c → G3 → FLOOR 0.90 → V1:**

| Slate | Sport | Legs | Blocked G0c / G3 / floor / V1 | Clean (games) | Product, all | Product, ≤ 3 per game | Product, κ ≤ 0.12 | H, all clean |
|---|---|---:|---|---:|---:|---:|---:|---:|
| Dec 27 | NBA | 545 | 353 / 42 / 5 / 67 | 78 (12) | 15.8x | 5.2x | 2.3x | **1.10** |
| Dec 27 | NFL | 217 | 158 / 2 / 4 / 28 | 25 (9) | 5.5x | 4.6x | 3.8x | 0.18 |
| Dec 27 | NHL | 26 | 0 / 2 / 15 / 1 | 8 (6) | 1.6x | 1.6x | 1.3x | 0.06 |
| Dec 28 | NBA / NFL / NHL / NCAAF | 173 / 27 / 32 / 10 | | 4 / 3 / 3 / 7 | 1.2x / 1.2x / 1.3x / 1.4x | | | |

Three things follow.
- Pooling three sports on the biggest night gives about **39x** (5.2 × 4.6 × 1.6) under the ≤ 3 cap.
- NBA's clean set breaks the H ≤ 0.357 budget by itself, because 46 of its 78 clean legs are \*PROT anchors at 96¢+ with κ 0.5–1.
- So the CLA-717 verdict, `NOT_BUILT_clean_supply` for 100x–1000x, holds **across every sport**. Cross-sport mixing raises reach (cross-game legs are independent, CLA-087) but not to 100x.

### 3.6 G0c on NFL (placed \*PROT YES, ticker date ≤ 26DEC26)

| Sport | Band | Rows | Unique legs | Games | Unique hit | Unique ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | ≥ 96¢ | 109 | 47 | 22 | 1.000 | 0.973 |
| NBA | < 96¢ | 1,105 | 476 | 29 | 0.821 | 0.875 |
| NFL | ≥ 96¢ | 9 | 3 | 1 | 1.000 | 0.960 |
| NFL | < 96¢ | 82 | 43 | 5 | **0.605** | 0.843 |

The NFL sub-96¢ shortfall is −24 pp on 5 game clusters: thin, but the same sign as NBA and three times the size. **G0c transfers to NFL.** The cheap NFL \*PROT κ in §3.5 is therefore not usable multiplier. CLA-748 §3 reached the same verdict from its own placed-leg calibration, and this result is consistent with it.

### 3.7 Dabble graded slips (`q6`)

41 slips, 654 legs (NBA 321, NHL 293, NFL 40). The legs sit near 0.60 hit (Dabble lines, not the 85%+ regime).

| Pair | Clusters | ρ | SE |
|---|---:|---:|---:|
| NBA opponents | 70 | −0.151 | 0.067 |
| NBA teammates | 60 | +0.144 | 0.083 |
| NHL opponents | 63 | +0.152 | 0.104 |
| NHL teammates | 58 | +0.163 | 0.142 |
| NFL | 11 | — | — (too few) |

No cell passes even z 2.5. Dabble rules are unchanged: exactly 16 legs, ranked by mid, ≤ 2 per game, V3, and CLA-748 D3x for football nights.

---

## 4. Transfer by sport: analog, data, expected effect, test plan

| Sport | Analog of the CLA-717 idea | Data on disk | Expected effect on leg / pair hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | V1 κ: proven. V2x: player NO vs opponent-blowout spread NO is a hazard. V3: holds. Per-game cap 5 (teammates independent) | Tracker Dec 3–26; real-leg panel; 2026-27 ESPN summaries with closing lines (344 games) | Hazard pair −0.8 pp; stack +0.9 pp. No single-leg change | Shadow V2x on forward tracker slates from Dec 29. Re-measure with Kalshi spread rungs (absolute margin) instead of the closing spread. Promote at forward z ≥ 3 on ≥ 60 games |
| **NFL** | V2x: RB rush ceilings × own/opp big spreads; receiving × tail totals; NFL tail middle (blowout NO × YES Over low). G0c holds. Teammate cap 3 per team | CLA-081 walk-forward rung probabilities 2022–26 (33,984 legs); nflverse lines 1999–2026; pool quotes; 5 placed games | Hazard −0.7 pp per pair; tail middle −0.7 pp; G0c −24 pp on sub-96¢ \*PROT | Already walk-forward (17/24). Forward: Week 17–18 shadow only after the holdout opens. Add Kalshi NFL alt-spread rung outcomes once graded. Promote V2x-NFL at forward z ≥ 3 on ≥ 30 games |
| **NHL** | V4' points-only teammate cap; points NO script-coupled to win/total; SOG script-neutral; spread NO legs are the boosters | Production pmf 361 games; tracker NHL props; only 20 lined games | Points NO + own moneyline YES −2.2 pp at a 50% leg; ≈ −0.7 pp at 85%+ game-line rungs. SOG pairs 0 | Pull ESPN NHL odds for Oct–Dec (only 20 joined now) to measure game-line pairs. Shadow V4' on tracker. Promote at z ≥ 3.57 combined (already 8.2 in-sample) |
| **NCAAB** (research only; excluded from live tickets) | V2 middle (CLA-717, −0.112) remains the cell. Spread × total independent (r 0.006). No player props in pool | Tracker lines; ESPN summaries 2,233 lined games | V2 −0.8 pp; CAP-L inert | No live use. Keep as the replication sport for V2x on game lines |
| **NCAAF** | Fav blowout × low total middle (0.54×) and spread × total r +0.119, both like NFL | 311 ESPN games with lines; 14 pool legs | Probably like NFL (−0.5 to −0.7 pp), not significant | Extend to 2024–25 seasons from `data/raw/cfb` if lines exist. Until then, apply the NFL tail-middle veto as a conservative default |
| **MLB** | V2x: K floor YES × YES Over low line is a hazard; K floor × NO Over high is a stack. Opposing starters independent (two K legs per game allowed) | 10,872 starts 2023–25 with as-of means and runs; no market lines on disk | Hazard −0.8 pp; stack +1.2 pp | Season-by-season walk-forward when Kalshi MLB K and total ladders return (spring 2027). Add F5 totals. Promote at forward z ≥ 3 on ≥ 60 games |

---

## 5. Rule set `lsr753_v1` (diff against `lsr717_v1`)

### 5.1 Leg miss-script signatures (m, t)

- `m = +1` means the leg misses when its own team beats the spread; `−1` means it misses when the own team falls short.
- `t = +1` means it misses on a high total; `−1` means a low total.
- Only components measured at |z| ≥ 3 are non-zero.

| Sport | Leg class | m | t | Evidence |
|---|---|---:|---:|---|
| NBA | player NO | +1 | +1 | §3.1 NBA (t component weak, 18 games) |
| NBA | player YES (\*PROT) | −1 | 0 | §3.1 NBA (SE 2.2; provisional) |
| NFL | RB rush NO | +1 | 0 | §3.1 (cover ρ +0.13 to +0.16) |
| NFL | receiving NO (yards, receptions) | 0 | +1 | §3.1 (over ρ +0.03 to +0.09) |
| NFL | RB rush YES floor | −1 | 0 | §3.1 |
| NFL | receiving YES floor | −1 | −1 | §3.1 |
| NHL | points / goals / assists NO | +1 | +1 | §3.1 |
| NHL | SOG NO, SOG YES floor | 0 | 0 | §3.1 (neutral) |
| MLB | K floor YES | 0 | +1 | §3.1 |
| MLB | K ceiling NO | 0 | −1 | §3.1 |
| any | spread NO on team X ("X wins by k+") | +1 | 0 | definition |
| any | spread YES / moneyline YES on X | −1 | 0 | definition |
| any | team total NO on X | +1 | +1 | definition |
| any | team total YES on X | −1 | −1 | definition |
| any | game total NO (tail Over NO) | 0 | +1 | definition |
| any | game total YES (Over a low line) | 0 | −1 | definition |

### 5.2 V2x pair rule

For two legs **in the same game** where at least one is a game-line leg:

```
m_b' = -m_b if team(a) != team(b) else m_b      # put b in a's team frame
s    = m_a * m_b' + t_a * t_b
s < 0  -> HAZARD: BLOCK the later-added leg      (Kalshi and Dabble)
s > 0  -> STACK : allowed; at most 2 stack pairs per game per ticket (price/concentration)
s == 0 -> neutral
```

- CLA-717 V2 is the case `total_no × total_yes` (s = −1).
- Two spread NOs on opposite teams are also s = −1: they cannot both miss.
- Player–player pairs are out of V2x scope. V3, V4' and the per-game caps handle them, because CLA-717 and CLA-748 found them independent except for the same player and NHL points.
- **Priority:** κ first, V2x second. Replacing 97¢ legs with 89¢ legs moves a 100x ticket's true win chance from about 0.09% to about 1.06% (CLA-717). A hazard pair moves it by about 1% relative.

### 5.3 Caps by sport (replacing CLA-717 CAP-G "conservative" defaults)

| Cap | NBA | NFL | NHL | NCAAF | MLB | Evidence |
|---|---|---|---|---|---|---|
| Legs per game | 5 | 4 (≤ 3 per team) | 2 | 3 | 3 (two starters' K allowed) | §3.4; CLA-748 |
| Teammate cap | none beyond V3 | none beyond V3 (−0.02) | **V4': 1 points/goals/assists NO per team**; SOG exempt | V3 | V3 (pitcher K + outs: same player) | §3.4 |
| Game lines per game | 2; spread + total allowed | 2; **no NO big-fav spread + YES Over low line** | 2 | as NFL | 2 | §3.3 |
| V2x | yes | yes | yes | yes (NFL table) | yes | §3.1–3.2 |

All other `lsr717_v1` gates stay as they are:
- G0a NCAAB block;
- G0b unprotected YES props;
- G0c \*PROT YES under 96¢ (now supported on NFL);
- G1 pregame only;
- G3 width/bid;
- the floor on `p_use`;
- V1 κ ≤ 0.25 (except \*PROT anchors);
- the H ≤ 0.357 budget;
- the `NOT_BUILT_clean_supply` verdict;
- no player NO ceiling traps;
- switch player instead of moving to a tighter rung;
- Protected Picks on;
- stakes in dollars;
- Dabble exactly 16.

### 5.4 Selection order (Kalshi rung)

```python
def build_rung_753(pool, M, now, floor=0.90, q=1.0):
    elig  = [l for l in pool if leg_verdict_717(l, now, "kalshi", floor).status == "ELIGIBLE"]
    anch  = top_k([l for l in elig if l.protected and l.side == "yes"], 4, key=-p_use)
    rest  = sorted([l for l in elig if l not in anch], key=lambda l: (kappa(l), -p_use(l)))
    chosen, ln, H = [], 0.0, 0.0
    for l in anch + rest:
        if violates(chosen, l, caps=("V3", "V4p", "CAP_G_753", "CAP_L_753")): continue
        if lint_ticket(chosen + [l])["verdict"] != "PASS":                      continue  # V2x
        if H + log(l.ask / p_use(l)) > 0.357:                                   continue
        chosen.append(l); ln += -log(l.ask); H += log(l.ask / p_use(l))
        if ln >= log(M / q): return BUILD(chosen, H, p_win=prod(p_use(x) for x in chosen))
    return NOT_BUILT("clean_supply", reachable=exp(ln))
```

`lint_ticket`, `pair_score`, `signature` and `greedy_select` are in `CLA-753_scripts/cla753_script_pair_lint.py`, which is read-only and has `--self-check`. The prototype needs the leg's team for spreads and team totals. Where the pool lacks a `team` field, it must be parsed from the ticker suffix; the prototype refuses to guess the margin frame when a team is unknown.

---

## 6. Worked examples (before the RFQ markup; stakes in dollars)

1. **NFL booster pairing (V2x hazard).**
   - Legs: KC RB rush-yards NO at 0.90 plus NO "LV wins by 10+" at 0.88, same game.
   - Signatures: RB NO (+1, 0); LV spread NO is (+1, 0) in LV's frame, which becomes −1 in KC's frame. s = −1, so **BLOCK** the second leg.
   - Replace it with NO "KC wins by 17+" (s = +1, a stack, allowed once) or a leg from another game.
   - On a $5 ticket at 100x ($500 payout) with a 0.75% true win chance, the hazard costs about 1% relative, roughly **$0.04 of expected value**. The rule is cheap to obey and cheap to break; obey it when supply allows.
2. **NHL stack.**
   - Legs: two BOS skaters' points NO plus NO "BOS wins by 2+".
   - V4' blocks the second points NO.
   - Points NO + BOS spread NO is s = +1 + 1 = 2, a stack (1 pair, allowed).
   - Swap the second skater for a BOS **SOG NO**. It is script-neutral and V4'-exempt.
3. **MLB (spring 2027).**
   - Legs: a starter's K floor YES (\*PROT, ≥ 96¢) plus "Over 6.5 runs" YES on the same game.
   - Signatures: K floor (0, +1); total YES (0, −1). s = −1, so **BLOCK**.
   - Pairing the K floor with NO Over 11.5 is a stack (+1.2 pp both-hit, maker markup expected).
4. **NFL game lines (tail middle).**
   - Legs: NO "BUF wins by 21+" (fav −7) plus YES "Over 30.5" (line 46.5), same game.
   - Signatures: spread NO (+1, 0); total YES (0, −1). V2x alone gives s = 0, but the CAP-L NFL tail-middle rule blocks the pair: 0.34× joint miss, about −0.7 pp.
   - **Implementation note:** the prototype checks this as a separate rule, `tail_middle()`, for NFL and NCAAF. It is not folded into the signature table, because giving `spread_no` a t component would mislabel receiving-NO pairs (§3.1: receiving NO × own +14 is 0.99×, not a stack).
5. **Dec 27-style night.**
   - Clean supply: NBA 5.2x, NFL 4.6x, NHL 1.6x under the caps, about 39x pooled.
   - All four rungs come back `NOT_BUILT_clean_supply`. V2x does not change that, because the pool has no player NO ceilings to pair with game lines.
   - Report to Blaine: "Clean legs reach about 39x across NBA, NFL and NHL tonight. The 100x+ rungs are not built. The cheapest NFL multiplier is \*PROT YES under 96¢, which G0c blocks (placed NFL sub-96¢ legs hit 0.61 vs a 0.84 ask)."

---

## 7. Shadow-output schema

**Pairs:** `shadow_lsr753_pairs_<YYYYMMDDTHHMM>.jsonl`, one row per same-game pair on a candidate ticket.

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `lsr753_v1` |
| `eval_ts` | ISO UTC | placer GET time |
| `ticket_kind`, `rung` | str, int | `kalshi` / `dabble16`; 100/250/500/1000 |
| `game`, `sport` | str | |
| `leg_a`, `leg_b` | str | ticker + side |
| `class_a`, `class_b` | str | §5.1 leg classes |
| `sig_a`, `sig_b` | [int, int] | (m, t) after the team-frame flip |
| `score` | int | s |
| `verdict` | str | `HAZARD_BLOCK` / `STACK` / `NEUTRAL` |
| `p_a`, `p_b` | float | `p_use` |
| `both_hit_indep` | float | p_a · p_b |
| `y_a`, `y_b`, `graded_ts` | int/null, ISO | at settlement |

**Tickets:** the CLA-717 ticket schema plus `v2x_blocks`, `stack_pairs`, `stack_over_cap` and `v4p_blocks`.

**Post-mortem tag** for each miss: `SCRIPT_HAZARD` if the missed leg was in a hazard pair that shadow would have blocked. Report the both-hit rate of shadow-blocked hazard pairs against Σ p_a·p_b each week. That is the forward test.

---

## 8. Promotion criteria

Nothing here enters live tickets, Dabble slips or live model code until Blaine has seen it and said yes.

1. **V2x (hazard veto).**
   - Forward shadow on ≥ 30 games per sport.
   - The realized both-hit of HAZARD pairs must sit below Σ p_a·p_b with a game-clustered t ≥ 3.0 pooled across sports, and the sign must hold in at least 3 of the 4 sports with data.
   - It is a structural cap that removes legs, so also report how many rungs it turned into `NOT_BUILT`.
2. **V4' (NHL points-only teammate cap).** In-sample z 8.2 already passes Holm. It needs 7 forward slates with the same sign, plus a check that exempting SOG does not raise teammate SOG ρ above 0.03.
3. **NFL tail middle (CAP-L NFL).** 27 seasons in-sample, stable by era. Forward: log the pair on every NFL ticket candidate and require the sign to hold on the first 30 games with Kalshi alt rungs.
4. **Per-sport game caps.** These are supply-limited, not accuracy-limited. Promote together with V2x.
5. **Any probability-changing use** of the coupling (copula pricing of the ticket). It is not proposed: the walk-forward Brier gain is 0.00002. It would need real-fee forward t ≥ 3.0, single-contract paper tests, the multiple-testing ledger and one untouched holdout.

---

## 9. Multiple-testing ledger (this brief)

| Pass | Looks | Best \|z\| | Survives Holm (≈ 221 looks, first bar z ≈ 3.69)? |
|---|---:|---|---|
| Q1 NFL pair types × class pairs | 12 | 21.9 (rec × rec yds, mechanical); 5.0 (teammates, different markets) | same-player mechanical; teammates −0.020 (negligible size) |
| Q1b NFL script at standard lines | 36 | 6.5 (RB rush NO × cover, pk); 5.8 (rec yds NO × over, pk) | **RB × cover (3 cells), receiving × over (2 cells), RB floor × cover (pk)** |
| Q1c NFL same-player market pairs | 3 | 21.9 | mechanical |
| Q1d NFL tail script ratios | 24 | descriptive (φ up to 0.12, about z 8.6 on 5,136 legs) | used in Q8 |
| Q8 NFL walk-forward | 1 (sign test) + 24 cells | p ≈ 0.03 (17/24) | no; supports the structural use only |
| Q2 NHL pair cells | 14 | 8.9 (same player); 8.2 (teammates' points) | **V3 and V4'** |
| Q2b NHL script | 9 | 15.1 (points × 7+ goals); 14.3 (points × win) | **points × win / total** |
| Q3 game lines (12 sport-eras × 6 stats) | 72 | 6.5 (NFL blowout × low total) | **NFL tail middle** |
| Q4/Q4b κ supply | descriptive | — | arithmetic |
| Q5 MLB | 8 | 27 (K × opponent runs) | **K × runs** |
| Q6 Dabble | 7 | 2.3 | none |
| Q7 NBA script | 8 | 5.8 (NO × opponent blowout) | **NBA NO × opponent blowout** |
| PROT by sport | 4 | NFL sub-96¢ −24 pp (5 games) | no (5 clusters); consistent with G0c |
| **Total** | **≈ 221** | | **0 probability promotions; 1 structural rule family (V2x) + V4' + NFL tail middle registered** |

---

## 10. Limitations

- **Script events, not Kalshi rungs.** The coupling is measured against closing spreads and totals. Kalshi alt rungs are absolute margins and totals, and their joint behaviour must be re-measured once graded rung outcomes exist for NFL, NHL and MLB game lines.
- **Model probabilities in NFL and NHL.** These are walk-forward and production pre-game probabilities, not mids. The NBA cells use real pre-tip mids, but only 35 games per event.
- **No market lines for MLB** on disk. MLB coupling is between realized runs and as-of K means.
- **NHL game lines:** only 20 lined games joined, so NHL spread × total is not estimated.
- **NCAAF:** 311 games, bowls included; the tail-middle evidence is directional only.
- **Pool supply:** three slates (Dec 26–28) in late December. NFL supply is Week 17-specific, and MLB is absent.
- **The prototype has not been executed.** It was desk-checked against its seven self-check cases. The CAP-L tail-middle rule is coded as `tail_middle()` and fires on any NFL/NCAAF `spread_no` + `total_yes` pair; it does not check whether the spread leg is on the favourite.
- **Placed NFL \*PROT** rests on 5 game clusters.

## 11. Reproduction

Run the programs in `CLA-753_scripts/README.md` against the listed sibling extracts. Every output (`q1*` … `q8*`, `gl_*`, `*_rows.jsonl`) is saved beside them. No pass needs network, SQLite or credentials.

## 12. Bottom line for the next Kalshi ladder or Dabble slip

- **Where the multiplier comes from:** unchanged from CLA-717. Use tight 86–93¢ legs by lowest κ, keep H ≤ 0.357, and report `NOT_BUILT_clean_supply` rather than padding a rung. Across NBA, NFL and NHL, clean supply topped out near 39x on Dec 27.
- **New pairing rule (shadow), V2x:** never put a player leg and a game-line leg from the same game on one ticket when they miss on opposite scripts. Examples:
  - a player NO ceiling with NO on the *opponent's* big spread;
  - an RB floor with NO on his *own* team's big spread;
  - a receiving NO with YES on a low game total;
  - an MLB K floor with YES on a low total.

  Same-script pairs are allowed, at most two per game.
- **NFL game lines:** never NO on a favourite's big alt spread plus YES on a low total in the same game (the tail middle).
- **NHL:** one points NO per team. SOG NO legs are exempt and script-neutral, so they are the NHL legs to stack beside NHL boosters.
- **\*PROT YES under 96¢ stays blocked** in NFL as in NBA (0.61 hit vs 0.84 ask).
- **Dabble:** no change. Exactly 16 legs, ranked by mid, ≤ 2 per game, one leg per player, V2x where game lines appear.
