# Edge R18 results — Kalshi cross-market sum coherence (2026-11-15 ~12:05 PM PT, Grok Bot, no Codex)

Prereg **2ae4b0c1** (HYPOTHESES_R18.md), committed before any feature, fit or outcome comparison. Runner `r18_run.py`, output
`results_r18.json`. Read-only on the cached Hunt B ladder extract (`cache/r18/ladder_last.json`, sha256 4120d4fb…) and cached Kalshi
settlements (`hunt_b_settlements.json`, sha256 e501be9a…). Zero network, zero Odds API, no orders. Walk-forward by PT date,
Oct 28 – Nov 13 (fits on earlier PT dates only). Real prices: Kalshi ask + taker fee. Game-clustered bootstrap, 4,000 reps, seed 18.
BH q = .10 over 16 endpoints.

**Verdict: NOT_GO on all 8. Nothing promoted, and no paper angle passes its go rule.** One endpoint survives FDR on log loss only:
R18-08a, NFL receiving-yards rungs, q < .001. Its bet ROI at ask+fee is null, and it has only 15 OOS games, so it fails the GO and
PAPER_LEAD rules.

| ID | Cohort | OOS rows/games | dLL C−B [95% CI] | q_LL | dBrier | Bets/games | ROI at ask+fee [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---|---:|---|---:|---|
| R18-01 | NBA PRA rungs ~ g_A (PRA − P−R−A) | 3305/108 | +0.00088 [-0.00113, +0.00298] | 0.82 | +0.00054 [-0.00030, +0.00144] | 77/43 | -5.3% [-19.2%, +6.9%] | 0.85 | NOT_GO |
| R18-02 | NBA P/R/A rungs ~ g_A | 12520/120 | -0.00034 [-0.00082, +0.00009] | 0.94 | -0.00014 [-0.00029, +0.00001] | 265/16 | -4.1% [-15.9%, +5.7%] | 0.85 | NOT_GO |
| R18-03 | NBA player points ~ g_B (Σ player pts − team pts) | 4630/102 | -0.00059 [-0.00198, +0.00077] | 0.85 | -0.00016 [-0.00068, +0.00035] | 103/12 | -4.4% [-21.2%, +11.5%] | 0.85 | NOT_GO |
| R18-04 | NBA TOTAL ~ g_B home+away | 2958/102 | -0.00879 [-0.03363, +0.01717] | 0.85 | -0.00324 [-0.01236, +0.00561] | 1428/76 | -1.4% [-15.6%, +12.6%] | 0.85 | NOT_GO |
| R18-05 | NHL player goals ~ g_C (Σ skater λ − λ_tot) | 4778/79 | -0.00501 [-0.01630, +0.00093] | 0.85 | -0.00030 [-0.00126, +0.00029] | 10/5 | -11.1% [-100.0%, +26.0%] | 0.85 | NOT_GO |
| R18-06 | NHL TOTAL ~ g_C | 713/79 | -0.13831 [-0.42949, +0.01229] | 0.85 | -0.00684 [-0.02633, +0.00448] | 311/72 | +1.0% [-11.1%, +13.0%] | 0.85 | NOT_GO |
| R18-07 | NFL pass yds ~ g_D (QB − Σ rec yds) | 276/15 | +0.01975 [-0.01981, +0.06343] | 0.82 | +0.00793 [-0.00745, +0.02397] | 143/15 | +11.2% [-15.7%, +40.1%] | 0.82 | NOT_GO |
| R18-08 | NFL rec yds ~ g_D | 1633/15 | +0.00620 [+0.00216, +0.01032] | 0.00 | +0.00216 [+0.00096, +0.00346] | 370/14 | -0.2% [-18.4%, +15.9%] | 0.85 | NOT_GO |

The incumbent is B = logit recalibration of the Kalshi mid. On Kalshi legs the live model's blend weight is about 0, so the market is
the incumbent. C = B + c·g, where g is the coherence gap. dLL > 0 means C is better. q = 0.00 means bootstrap p = 0/4000.

## What it means
* **Kalshi's separate ladders already add up.** In NBA, PRA − (P+R+A) centres have mean +0.28 and SD 1.22 points. Only 3.5% of
  1,247 player-games are off by more than 3 points. Where they disagree, the fitted c on PRA rungs is consistently negative: when
  PRA sits above its components, the PRA YES hits less often. That is the same "PRA is rich" finding as Hunt B. It is not a
  tradable edge: dLL +0.0009 with a CI spanning 0, and ROI −5.3%.
* **Team-points, NHL goals and game-total coherence add nothing.** Every NBA and NHL dLL point estimate except PRA is negative.
  NHL coefficients were unstable on early dates (c ≈ −1.2 on Nov 4–5 with fewer than 40 training games), and that drove R18-06's
  large LL loss.
* **NFL QB-vs-receivers (R18-08)** is the only real signal in the round. When the QB's passing-yards centre is above the
  residualised sum of his listed receivers' centres, the receivers' YES rungs hit more often (c > 0 on all 3 test dates). The LL and
  Brier gains are positive with CIs excluding 0, and the result survives FDR. But the bets are flat (−0.2% [−18.4, +15.9], 370 bets
  in 14 games), and the data covers only 3 PT test dates (Nov 8/9/12). It cannot be promoted (needs ≥ 60 games and a positive ROI
  CI). The only reasonable follow-up is a fixed-spec forward check on later NFL weeks (same residualisation, no refit of the
  spec). That needs a new prereg; it is not done here.

## Implementation note (disclosed)
The first run had a team-code parsing bug: event code `MINMIA` was split as `MI`/`NMIA`, with the same issue for some NFL codes.
That broke team assignment for g_B and g_D. I found it in a post-run sanity check of the parsed team codes and fixed it to use
exact spread-ticker team codes first. The fix is pure parsing; no spec, threshold or cohort changed. The pre-fix run had the same
qualitative outcome for NBA/NHL (all NOT_GO). Pre-fix NFL had only 2 OOS games because most NFL teams failed to parse. All
reported numbers are post-fix.

## Limits
* The extract is the Nov 14 ~10:25 AM PT Hunt B scan, so the universe ends Nov 13. Nov 14–15 settlements are not cached, and no
  network was used.
* Last pregame quotes for different ladders can be minutes apart. Centres are medians, not means, for skewed stats (rec yds); the
  walk-forward residualisation absorbs the average offset but not per-player skew.
* DNP/void ('scalar') rows are dropped.
* H_SPREAD, Hunt A and Hunt B forward tests are left to their own preregs and were not run here. H_SPREAD needs the Nov 15–16 slates.

## Do not retest
Do not retest on this data: Kalshi cross-ladder sum coherence (PRA vs P+R+A, Σ player points vs Kalshi team points, Σ NHL skater
goal λ vs total λ) as a pricing feature for NBA/NHL. NFL QB-vs-receiver coherence is open only as a new fixed-spec forward test.
