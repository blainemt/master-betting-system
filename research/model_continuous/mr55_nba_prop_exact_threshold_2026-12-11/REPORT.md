# MR-55 REPORT: does the NBA prop model under-weight P(stat == X), and is the X+ mapping off by one? (Dec 11 2026, PT)
Paper only. Prereg commit 081e6cdcb (written before any score). Nothing live touched, no pushes, no Codex. Bootstrap: game-clustered, 2000 draws, seed 20261211.

## Verdict
- **BUG: NO (high confidence).** The served X+ mapping is P(Y >= X), equality included. It reproduced the recorded `model_p` on 286 of 286 unique Dec 10 ticket legs to 2.2e-16 (NO legs as 1 - P(Y>=X)). The two off-by-one alternatives, P(Y>X) and P(Y>=X-1), matched zero legs. Code reading agrees: `research/live_snipe/*/fwpool.py rr_p` uses `sum(pmf[k:])` with k = Kalshi threshold; `app_picks.py` / `models/capture_alias.py` use `1 - sum(pmf[:floor(line)+1])` with `recorder/kalshi_alt.py` setting line = threshold - 0.5. Same quantity.
- **Exact-threshold deficiency: DROP, not real for any stat (moderate-high confidence).** No stat passes the prereg rule R2. The 5 of 14 NO misses that landed on the line is fewer than the model expected (see Dec 10 below).
- **Distribution variants: no change recommended for live (low confidence on economic value).** Six variant/stat pairs clear the letter of the prereg rule R3 but by 0.00003 to 0.0014 nats per event and not in the 0.85-0.95 band where legs are bought. Overall **KEEP** (no change to the served mapping or distribution), with two follow-ups flagged below.

## Counterarguments first (against my own verdict)
1. Scout's 5 of 14 is not evidence of missing mass. Under the model's own pmf, the share of NO-leg misses that sit exactly on X is 8.2/20.0 = 41% on Dec 10 (model expected 8.22 exact ties and 19.99 misses among 197 NO legs; observed 5 and 14). P(>=5 ties) = 0.92 and P(>=14 misses) = 0.94 under the model. The slate had fewer misses and fewer ties than expected.
2. The pooled "no gap" result hides offsetting thresholds. By threshold, inside the tradable band (V0 P(NO) 0.85-0.95; exploratory, post hoc), 3PT NO legs at X=3 and X=4 miss more than the model says in all three datasets: pooled X in {3,4} miss gap +2.18pp [+1.60,+2.77] (2024-25), +0.88 [+0.36,+1.43] (2025-26), +1.20 [+0.12,+2.35] (2026-27 live); the exact-mass-at-X gap is +1.15, +0.33, +1.07pp (live CI [+0.18,+2.01]). X=5,6 go the other way (-1.0, -1.3, -1.2pp). Pooled over thresholds they cancel. This is the one place Scout's intuition has support, for 3PT only, and it is hypothesis-generating (found after I looked by X).
3. 2026-27 is only ~300 games, so forward CIs are wide; "not negative forward" is weak evidence.
4. The prereg R3 has no materiality floor. I flag that as a prereg gap: several "passes" are statistically real and economically nothing.

## Data and reproduction
- D1 (past seasons, out of sample): refit of the served pipeline in the repo's own monthly expanding folds (train strictly before the test month), 2024-25 (the season the distribution family was selected on, so not fully clean) and 2025-26 (frozen holdout), ~26k player-games per stat per season.
- Reproduction check: my refit's event log loss matches the repo's `results.json` holdout summary for all four markets to 5 decimals (PTS 0.35830, REB 0.42149, AST 0.34414, 3PT 0.45000; cv also matches). So these are the served model's real OOS predictions.
- D2 (2026-27 forward): served pmfs from `data/predictions/nba_*.json` (latest pre-tip snapshot per event+player) joined to realized boxes: 6,225 player-games (played, not Out, not cold start), Oct 21 to Dec 9 (box files cover roughly 300 games; Dec 10 PT games are not in the box files).
- D3: the 6 Dec 10 tickets: 286 unique (ticker, side) legs (1,033 ticket-legs), 284 graded. `nba_2026-12-10.json` reproduces model_p for all.
- Served family (verified in code): points and rebounds = GLM mean x EmpiricalCount (smoothed Pearson-residual quantiles, continuity corrected); assists and threes = GLM mean x NB2 (one alpha per stat). Not Poisson.
- A bug in my own pmf export (off by one in column indexing) was caught and fixed before any result was computed.

## Exact-threshold calibration gap, NO legs with V0 P(NO) >= 0.80 (set S2, all Kalshi ladder thresholds), pp [95% CI]
| Stat | Season | events | exact obs % | exact model % | exact gap | miss (Y>=X) gap | exact share of misses, obs vs model |
|---|---|---|---|---|---|---|---|
| 3PT | 2024-25 | 100,611 | 2.97 | 2.90 | +0.07 [-0.03,+0.17] | +0.37 [+0.18,+0.55] | 62.6% vs 66.4% |
| 3PT | 2025-26 | 102,398 | 2.88 | 2.96 | -0.09 [-0.19,+0.02] | +0.03 [-0.14,+0.21] | 64.0% vs 66.4% |
| 3PT | 2026-27 | 24,268 | 2.95 | 3.01 | -0.06 [-0.26,+0.15] | -0.10 [-0.42,+0.25] | 66.1% vs 66.0% |
| REB | 2024-25 | 135,316 | 1.46 | 1.39 | +0.07 [+0.00,+0.14] | -0.01 [-0.17,+0.14] | 42.1% vs 40.0% |
| REB | 2025-26 | 137,859 | 1.39 | 1.41 | -0.03 [-0.09,+0.04] | -0.32 [-0.45,-0.17] | 42.6% vs 39.6% |
| REB | 2026-27 | 32,684 | 1.39 | 1.41 | -0.02 [-0.14,+0.11] | -0.53 [-0.77,-0.29] | 46.0% vs 39.6% |
| AST | 2024-25 | 113,284 | 1.63 | 1.52 | +0.11 [+0.04,+0.18] | +0.32 [+0.19,+0.45] | 53.2% vs 55.5% |
| AST | 2025-26 | 114,132 | 1.62 | 1.52 | +0.10 [+0.02,+0.17] | +0.24 [+0.12,+0.38] | 53.7% vs 55.0% |
| AST | 2026-27 | 27,128 | 1.50 | 1.53 | -0.03 [-0.16,+0.12] | +0.06 [-0.18,+0.31] | 52.8% vs 54.8% |
| PTS | 2024-25 | 164,126 | 0.64 | 0.56 | +0.08 [+0.04,+0.12] | -0.06 [-0.19,+0.07] | 22.8% vs 19.5% |
| PTS | 2025-26 | 165,056 | 0.58 | 0.56 | +0.03 [-0.01,+0.06] | -0.29 [-0.41,-0.17] | 22.0% vs 18.9% |
| PTS | 2026-27 | 39,373 | 0.50 | 0.56 | -0.06 [-0.12,+0.01] | -0.65 [-0.85,-0.44] | 21.9% vs 19.0% |
Events overlap heavily within a player-game (all ladder rungs), hence the game-clustered CIs.
- R2 (exact gap > 0 with CI lower > 0 on 2025-26, point > 0 in 2024-25, not negative forward): fails for all four. Assists comes closest: +0.10pp absolute (about 7% relative) with CI above 0 in both past seasons, but -0.03pp forward. Not real by the rule; the whole size is a tenth of a point.
- Only the 3PT/REB point masses were asked about: 3PT and REB exact gaps are within +-0.1pp, CIs include 0 in 2025-26 and forward.
- Miss-side (tail) gap on S2 is negative (the model is slightly conservative on safe NO legs) for REB and PTS in 2025-26 and forward: hit more than modeled. That is the opposite direction of an overrated NO.
- PIT (randomized, seed 20261211): 3PT and AST are flat in past seasons (deciles 9.5-10.7%). PTS has an overfull bottom decile (12.2% 2024-25, 12.3% 2025-26): more low-end games than the model gives. 2026-27 forward: points 14.4% bottom / 8.6% top, rebounds 11.1% / 8.5%; the served mean is running high (mean y - mu: PTS -0.48 [-0.63,-0.34] per player-game on a 10.8 mean vs -0.06 in 2025-26; REB -0.14 [-0.20,-0.07]; AST -0.05; 3PT -0.04 [-0.07,-0.01]). That is a live-mean issue, not an exact-threshold issue.

## Dec 10 legs (descriptive; 197 NO legs, 87 YES legs, 284 graded)
| group | n | misses | mean model_p | hit | exact on line (obs) | exact expected by model | misses expected by model |
|---|---|---|---|---|---|---|---|
| NO 3PT | 68 | 5 | 90.0% | 92.6% | 3 | 4.07 | 6.77 |
| NO REB | 44 | 1 | 89.9% | 97.7% | 1 | 1.66 | 4.44 |
| NO AST | 27 | 2 | 89.8% | 92.6% | 0 | 1.38 | 2.77 |
| NO PTS | 58 | 6 | 89.6% | 89.7% | 1 | 1.10 | 6.01 |
| NO all | 197 | 14 | 89.9% | 92.9% | 5 | 8.22 | 19.99 |
The five on the line: Sidy Cissoko 3PT 4, Tari Eason 3PT 3 (Scout wrote "Teason"), Dillon Brooks 3PT 5, Mikal Bridges PTS 20, Matisse Thybulle REB 6. Model mass at that exact value was 3.2%, 6.1%, 4.7%, 2.2%, 4.0%. Dec 10 NO legs missed less than the model predicted in every stat except points (6 vs 6.0). Raw `model_p` is below the ask on 13 of 23 misses as Results & Grading found; this study does not test asks (no historical asks in D1/D2).

## Variants: out-of-sample log loss on X+ events (dLL = LL(V0) - LL(variant); positive = variant better; P-B = parameters fit on 2024-25 OOS rows, tested 2025-26; "live" = fit on 2024-25+2025-26, tested 2026-27)
Primary set S2 (NO legs, V0 P(NO)>=0.80), nats per event, [95% CI]. Holm family 23 tests, floor p = 0.0115.
| Stat | Variant | P-B 2025-26 S2 | live 2026-27 S2 | S3 (YES>=0.80) hold | R3 |
|---|---|---|---|---|---|
| REB | V3 mean-variance NB | +0.00132 [+0.00092,+0.00175] | +0.00109 [+0.00035,+0.00199] | +0.00310 | PASS |
| REB | V4 zero/one inflation | +0.00003 [+0.00001,+0.00004] | +0.00006 | +0.00334 | PASS (immaterial) |
| REB | V2 NB2 refit | -0.00097 | -0.00002 | n/a | fail |
| AST | V3 mean-variance NB | +0.00138 [+0.00085,+0.00199] | +0.00072 [-0.00042,+0.00203] | -0.00040 | PASS (live CI includes 0) |
| AST | V6 hot-game tail | +0.00046 [+0.00028,+0.00065] | +0.00049 [+0.00016,+0.00089] | +0.00057 | PASS |
| 3PT | V6 hot-game tail | +0.00013 [+0.00008,+0.00018] | +0.00006 [-0.00003,+0.00017] | +0.00013 | PASS (immaterial) |
| 3PT | V3 mean-variance NB | +0.00114 [+0.00047,+0.00194] | +0.00069 [-0.00100,+0.00303] | -0.00132 | fail (e: YES legs worse) |
| PTS | V4 zero/one inflation | +0.00004 [+0.00002,+0.00006] | +0.00011 | +0.00189 | PASS (immaterial) |
| PTS | V3 mean-variance NB | +0.00114 [+0.00047,+0.00196] | -0.00064 [-0.00145,+0.00031] | -0.00037 | fail (d: forward negative) |
| all | V1 Poisson | -0.0022 to -0.049 | worse | worse | fail |
| all | V5 minutes-variance zero inflation | -0.00004 to -0.00037 (REB/AST/3PT/PTS) | not scoreable | S3 mixed | fail |
| PTS | V6 hot-game tail | -0.00711 | -0.00591 | -0.0303 | fail |
- PTS V6 is built on NB2, which is far worse than V0's empirical family for points, so its comparison with V0 is confounded. Paired against its own base (V2), the hot-game increment is +0.00008 [-0.00010,+0.00029] (hold S2) and -0.00032 [-0.00051,-0.00007] (live S2) for points, +0.00045 [+0.00028,+0.00064] / +0.00047 [+0.00015,+0.00086] for assists, +0.00010 / +0.00005 (CIs include 0 live) for threes. Heavier tails do not help points or threes in any way that matters; assists gain 0.0005 nats.
- Rule R3 outcome: threes_V6, rebounds_V3, rebounds_V4, assists_V3, assists_V6, points_V4 pass the letter of the rule. Effect sizes are 0.00003 to 0.0014 nats per event. For scale, the served model beats the old v1 baseline by about 0.012 on the same kind of event. Only REB V3 is consistent in sign everywhere (S1-S4, P-A cv, P-A hold, P-B hold, live).
- In the tradable band (V0 P(NO) 0.85-0.95, exploratory), the picture is weaker: REB V3 +0.00033 [+0.00001,+0.00064] (hold) and -0.00015 [-0.00082,+0.00055] (live); AST V3 +0.00060 and -0.00068 (CIs include 0); PTS V3 +0.00085 hold but -0.00170 [-0.00317,-0.00016] live; 3PT V3 +0.00183 [+0.00127,+0.00239] hold and +0.00176 [+0.00059,+0.00288] live (but it fails the YES-leg guard on S3). The V3 gains come mostly from very safe NO events (p > 0.95), not the legs bought at 0.85-0.95.
- On the 284 Dec 10 legs (descriptive): mean log loss V0 0.2795, V3 0.2771, V4 0.2795, V2 0.2866, Poisson 0.3096.
- Exact-threshold specifically: none of V2-V6 changes the S2 exact gap by more than 0.06pp in 2025-26 (Poisson V1 moves it by +0.4pp for points, in the wrong direction); none is an exact-mass fix.

## Low YES floors for role/bench players (S4: REB 2+, AST 2+, PTS 5+, V0 p>=0.80, min_mean10 < 20; not in R3)
- REB 2+ role players, 2025-26: hit 85.5% vs model 89.9%, gap -4.39pp [-5.93,-3.00], n=2,205 events; worse with higher minutes variance (tercile gaps -2.6, -4.6, -6.0pp, each CI below 0). V5 (minutes-variance inflation) improves log loss +0.0075 [+0.0045,+0.0110] (P-B 2025-26) and +0.0078 [+0.0045,+0.0113] (2024-25); V4 +0.0042 [+0.0024,+0.0063]; V3 +0.0036.
- Without the role filter (so it can be tested forward): REB 2+ at V0 p>=0.80 hit 91.8% vs 92.4% (-0.64pp [-1.11,-0.21], n=13,939) in 2025-26 and 90.8% vs 92.3% (-1.46pp [-2.45,-0.48], n=3,302) in 2026-27; V4 improves log loss +0.0034 and +0.0043 (CIs above 0). PTS 5+: -0.82pp [-1.24,-0.39] and -1.84pp [-2.88,-0.86]. AST 2+ is the opposite (+1.5pp hold, +0.8 forward n.s.).
- So role-player low floors, especially 2+ REB, are overrated by about 0.6 to 4.4pp depending on filter. This matches the Dec 10 da Silva 2+ REB YES miss and earlier dud-game findings. It is a real, forward-consistent finding but outside the prereg promotion rule; it needs its own prereg (minutes features are not in the live pmf files).

## What I recommend
1. No change to the X+ mapping (no bug) and none for exact-threshold mass.
2. Do not wire any distribution variant live this round. If a queue slot is free: REB V3 (mean-variance NB instead of the empirical family) is the cleanest statistical win, +0.0013 nats, but unproven in the 0.85-0.95 band.
3. New hypotheses worth a prereg (both found after looking, so not tested here): (a) 3PT NO legs at X=3 and 4 in the 0.85-0.95 band are ~1pp (past) to 1.2pp (live) more likely to miss than the model says, mostly through mass exactly at X; (b) role-player 2+ REB / 5+ PTS YES floors are overrated, REB by 0.6-1.5pp unfiltered.
4. Live served PTS mean is running about 0.5 pts high in 2026-27 (PIT bottom decile 14.4%); that is a separate calibration problem and affects YES points legs.

## Caveats
- 2024-25 is the season the family was selected on; 2025-26 is the only clean holdout, 2026-27 is ~300 games with live adjustments the refits do not have, and D2 has no minutes features (V5 and the role filter cannot be scored forward).
- S2 events are every Kalshi ladder rung with P(NO) >= 0.80, which is dominated by very safe rungs. The 0.85-0.95 band analyses are exploratory and not preregistered, as are all by-threshold cuts, V6-vs-V2, extras 1-6, and the Dec 10 log losses.
- Served pmfs are conditional on playing; DNPs and voids are excluded. No historical asks, so nothing here is about price edge.
- The 23-test Holm family uses a floor p of 0.0005 per test (2000 draws); it cannot discriminate below that.
- Players correlate within games; CIs are game-clustered, but legs also share players across rungs.
- Intermediate arrays are in /tmp/mr55 (not committed). Rebuild: d1_build.py, d2_build.py, d3_dec10.py, analyze.py, analyze_extra*.py, build_results.py.

## Confidence
- No off-by-one bug: high. No pooled exact-threshold deficiency for 3PT/REB/AST/PTS: moderate-high. Variant gains being economically useful: low. 3PT X=3,4 miss gap: low-moderate (post hoc, 3 datasets same sign). Role-player REB floor overrating: moderate.
