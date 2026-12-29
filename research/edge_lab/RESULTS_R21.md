# RESULTS R21 — DailyFaceoff NHL deployment/goalies, RotoWire NBA projected minutes, ladder steepness (prereg 75096a1a)

Run: research/edge_lab/r21_run.py → results_r21.json (stdout: r21/stdout.txt). Walk-forward Oct 28–Nov 13, fits on earlier PT dates only, lineup
features only from captures with captured_at < Kalshi start on the game's PT date (prior = earlier snapshot days), real Kalshi ask+fee,
game-clustered bootstrap (4,000, seed 21), BH q=.10 over 16 endpoints. Spec followed exactly; no post-outcome changes. A coverage-only dry run
(feature counts / name-match rate, no outcomes or fits) was done before the scored run: NHL ladder→DFO name match 3,556/3,725 (95%).

| ID | Cohort | OOS rows/games | dLL C−B [95% CI] | q_LL | Bets/games | ROI at ask+fee [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---:|---|---:|---|
| R21-01 | NHL props ~ DFO PP1 flag | 6760/67 | -0.00139 [-0.00335, +0.00045] | 0.96 | 402/31 | -9.4% [-23.1%, +1.9%] | 0.96 | NOT_GO |
| R21-02 | NHL fwd props ~ DFO line promotion | 4763/63 | -0.00167 [-0.00447, +0.00150] | 0.96 | 222/28 | -12.2% [-32.1%, +10.6%] | 0.96 | NOT_GO |
| R21-03 | NHL props ~ opp backup g1 (DFO) | 5901/58 | -0.00191 [-0.00610, +0.00197] | 0.96 | 755/21 | -3.7% [-19.6%, +11.4%] | 0.96 | NOT_GO |
| R21-04 | NHL TOTAL ~ # backup g1 (0-2) | 279/31 | -0.00930 [-0.02877, +0.00932] | 0.96 | 73/23 | -17.0% [-38.7%, +4.6%] | 0.96 | NOT_GO |
| R21-05 | NBA props ~ RW proj-min change | 5226/56 | +0.00125 [-0.00113, +0.00352] | 0.96 | 271/41 | -1.7% [-12.6%, +8.8%] | 0.96 | NOT_GO |
| R21-06 | NBA props ~ RW teammate min vacated | 6721/73 | -0.00251 [-0.00515, +0.00046] | 0.96 | 433/13 | -9.0% [-19.9%, +6.6%] | 0.96 | NOT_GO |
| R21-07 | NBA props ~ ladder steepness x logit(mid) | 22357/120 | +0.00009 [-0.00029, +0.00047] | 0.96 | 156/20 | -1.1% [-9.6%, +7.6%] | 0.96 | NOT_GO |
| R21-08 | NHL props ~ ladder steepness x logit(mid) | 3496/107 | -0.00061 [-0.00157, +0.00009] | 0.96 | 1151/96 | -5.5% [-16.7%, +6.4%] | 0.96 | NOT_GO |

**Verdict: all 8 NOT_GO, every q = 0.96, nothing promoted, no paper lead.** No dLL CI excludes zero favourably; no ROI CI excludes zero.
Notes:
* DailyFaceoff info (PP1 unit, line promotion vs prior snapshot, opponent/both teams' projected g1 ≠ modal starter) is already in the Kalshi
  last-pregame NHL price. Fitted c on PP1 is small (+0.055 last date), line promotion slightly negative (−0.16), backup goalie +0.09/+0.10 —
  none improves log loss. "Backup g1" fires on 35% of rows (DFO g1 at ~2 PM PT is often not the confirmed starter), a stated limitation.
* RotoWire projected-minutes change (R21-05) is the best endpoint (dLL +0.00125 [−0.00113, +0.00352], p=.15) but c is NEGATIVE on the last fit
  (−0.04, i.e. opposite to "Kalshi under-reacts") and ROI −1.7%; teammate minutes vacated (R21-06) worsens LL (CI upper +0.00046).
* Ladder steepness × price: c is negative as expected (steep ladders slightly over-confident; −0.17 NBA, −0.23 NHL) but tiny and not
  significant (NBA dLL +0.00009, NHL −0.00061); ROI −1.1% / −5.5%.
* RW coverage is partial (paywalled teams have one NULL row); RW team labels were used as-is.
Do not retest DFO PP1 / line promotion / DFO-g1 backup goalie, RW projected-minutes change / vacated minutes, or ladder-slope × price
interactions as Kalshi-price corrections on this data. A confirmed-starter goalie source (not DFO g1 at 2 PM) would be a different test.
