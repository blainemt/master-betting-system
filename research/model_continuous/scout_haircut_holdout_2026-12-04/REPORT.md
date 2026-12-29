# REPORT MR-32: Scout #198 (NBA rebounds -0.9pp) and #199 (NHL points -3pp) on the 2026-27 holdout
PREREG committed first (see git log, commit "MR-32 PREREG"). Paper only; no live code; DBs mode=ro; no Odds API. Scripts: fetch.py, build.py, score.py, kalshi.py, partc.py, addendum_nba_absent.py (post hoc). Results: results_core.json/.txt, results_kalshi.json/.txt, results_partc.txt, score.log. Not committed (size/regenerable): ladder.pkl (180 MB), lines_raw.pkl, *.pkl.

## Counterarguments first
1. **Different anchor than the scouts.** The scouts used a multi-book consensus on the modal line (quotes_nba/nhl.pkl, 13 books). The 2026-27 holdout has Pinnacle only as a two-sided anchor (latest pregame slot, mostly T-60m/T-15m/T-3m). Pinnacle-only no-vig p is noisier than a consensus, which adds noise to the legs and could move the gap in either direction. The gaps below are tests of "does the rule fix the 2026-27 Pinnacle-anchored artifact", not an exact replication.
2. **The decisive A question (scratches) is outside the scout's design.** The scout graded played-only games. A -0.9pp haircut is tiny next to the real scratch risk in this holdout (below), so passing or failing a ±0.5pp test on played legs says little about what it costs to hold a rebounds floor.
3. **Cluster-bootstrap CIs are wide relative to the decision band.** For A the CI half-width on a group gap is about ±1.3 pp, the band is ±0.5 pp. "Within ±0.5pp" is a point-estimate rule here; no arm is CI-supported at ±0.5. Holm p-values are all 1.0 under the played-only treatment.
4. **I had seen MR-31's pooled rebounds result before writing the rule** (plain gap -0.19 pp, n=7,587), so the A prior was already "uncut is near zero". Stated in PREREG section 0.
5. **B is mechanically thin**: Pinnacle has a 1.5 NHL points line on only 220 of 3,589 anchors; a 0.5-line player never reaches p >= .70, so every B leg is a 1+ point floor off a 1.5 line (the scout's only route to an 80% NHL points leg).

## A. NBA rebounds, flat -0.9 pp (artifact r), played-only (b) = decision basis
Data: 2,343 Pinnacle rebounds anchors, 256 games; 2,237 played, 27 DNP, 79 absent from the completed box (all 79 are genuine absences, none name mismatches; PREREG treats them as excluded in (b) and (a); see post-hoc below). Legs off 1..6 below the main line: 10,431 in U (games 256).

| own p >= .80 (b) | n legs | games | mean p | hit | hit - p (95% CI), pp |
|---|---|---|---|---|---|
| UNCUT low (<5) | 2,169 | 249 | .9193 | .9156 | -0.37 [-1.83, +0.98] |
| UNCUT high (>=5) | 4,415 | 256 | .9284 | .9264 | -0.20 [-1.36, +0.95] |
| CUT low | 2,097 | 249 | .9143 | .9213 | +0.70 [-0.81, +2.01] |
| CUT high | 4,314 | 256 | .9223 | .9298 | +0.75 [-0.36, +1.83] |
| UNCUT all / CUT all | 6,584 / 6,411 | 256 | | | -0.26 [-1.17,+0.62] / +0.73 [-0.16,+1.59] |

Brier (b): uncut .12303, cut .12300, d = -0.30e-4 [-2.27, +1.74]; log loss uncut .38709, cut .38720, d = +1.12e-4 [-10.49, +12.31]. On p >= .80 legs: dBrier +0.35e-4, dLL +3.9e-4 (worse). Holm (6 tests): all p_holm = 1.0.
**Rule check:** KEEP needs both CUT groups within ±0.5 pp: they land at +0.70 and +0.75 (overshoot), and log loss is not better, so **KEEP fails**. The uncut gaps (-0.37, -0.20) are already inside ±0.5 pp, so under the scout's own kill rule the verdict is **UNNEEDED** (no fix needed on played legs; 249/256 games per group, not TOO SHORT). Confidence the -0.9 pp cut should NOT be adopted as a played-only calibration fix: **~85%**. Confidence the true uncut played-only gap is within ±0.5 pp: only ~55% (CI ±1.3 pp).
Band note (descriptive): low group 80-90% band uncut -2.27 [-5.47,+0.76] (n=723); this is where the scout's low-line problem lives, and the cut moves it to -0.34. Too noisy to act on.

### Scratch sensitivity (this is where the haircut has something to do)
| treatment | UNCUT gap low / high / all (pp) | CUT gap low / high / all | dBrier cut-uncut | dLL cut-uncut |
|---|---|---|---|---|
| (a) DNP/0-min as loss (27 players) | -1.37 / -1.45 / -1.42 [-2.42,-0.41] | -0.33 / -0.51 / -0.45 | -2.16e-4 [-4.25,-0.04] | -22.1e-4 [-37.4,-6.9], Holm .045 |
| (a2, POST HOC) + the 79 'absent from box' as loss (106 scratch anchors = 4.5% of anchors) | -4.64 / -4.28 / -4.40 [-5.62,-3.22] | -3.61 / -3.34 / -3.43 | -7.00e-4 [-9.31,-4.77] | -75.4e-4 [-96.3,-54.9] |
Reading: the cut "wins" only when scratches count as losses, and then it recovers about 1 pp of a 4.4 pp gap. It is a poor substitute for scratch handling. Whether Kalshi settles a scratched player's rebounds floor as a loss (versus void) is unverified; that single fact moves the answer from -0.3 pp to -4.4 pp. (a2) was added after seeing (b)/(a) and is exploratory; it does not change the pre-registered verdict.

### Kalshi rungs (fee-adjusted y - ask - 0.07 ask (1-ask); live floor rule min(p, ask) >= .80 and ask >= .825)
| (b) played-only | n | games | hit | mean ask | return (95% CI) |
|---|---|---|---|---|---|
| ask only | 2,021 | 241 | .9099 | .9087 | -0.45% [-1.79, +0.95] |
| UNCUT-selected | 2,014 | 241 | .9101 | .9090 | -0.45% [-1.73, +0.84] |
| CUT-selected | 2,005 | 241 | .9107 | .9093 | -0.42% [-1.67, +0.85] |
| uncut not cut | 9 | 8 | .7778 | .8356 | -6.7% [-39.8, +15.5] |
The cut removes 9 of 2,014 legs (0.4%): at the live floor (min with the ask, ask >= .825) it is a no-op. Under (a2) the same sets return -4.1% [-5.8, -2.5] (uncut), -4.1% (cut), -4.2% (ask only): the loss is scratch risk, priced by neither arm nor by Kalshi. Under (a) (27 DNP) -1.26% / -1.24%.

**A verdict: do not adopt (UNNEEDED / KEEP fails). Confidence ~85%.** Plain English: on rebounds floors, the model already matched what happened for players who played, and shaving 0.9 pp makes it slightly too cautious; the real problem is players who don't play.

## B. NHL points, Poisson with -3 pp
Data: 3,589 Pinnacle NHL points anchors (3,390 played, 44 absent from the box, 22 fuzzy-name, 133 no box/completed game yet); 3,434 anchors with a box row of a kind used, 235 games. Legs in U: 1,758 (played-only). Because every leg at p >= .70 is a 1+ floor off a 1.5 line: S80 n = 26 legs (20 games), S70 n = 171 (130 games), S70+ n = 197 (131 games). **n < 300, so TOO SHORT, descriptive only, no verdict (PREREG).**

| (b) played-only, uncut p | n | games | mean p | hit | hit - p (95% CI) pp | cut: hit - (p-.03) |
|---|---|---|---|---|---|---|
| S80 (p >= .80) | 26 | 20 | .8197 | .8846 | +6.50 [-6.94, +18.09] | +9.50 [-3.94,+21.09] |
| S70 (.70-.80) | 171 | 130 | .7347 | .7485 | +1.38 [-5.37, +8.08] | +4.38 [-2.37,+11.08] |
| S70+ pooled | 197 | 131 | .7459 | .7665 | +2.06 [-4.04, +8.21] | +5.06 [-1.04,+11.21] |
CUT own-selection (p_c >= .80) has n=7 (all hit); p_c 70-80: n=98, +5.58. Brier uncut .23432, cut .23513 (d +8.1e-4 [-10.0,+26.2]); LL .66054 vs .66237 (d +18.3e-4 [-19.4,+56.9]). Holm (8): all >= .95. Scratch sensitivity (a, 44 absent as loss): S70+ uncut gap +0.54 [-5.81,+6.57], cut +3.54 [-2.81, +9.57]; n 201.
Kalshi rungs (live floor rule): ask >= .825 and min(p,ask) >= .80 selects only 11 legs (uncut, all hit, return +14.9% [+14.4,+15.4]) and 7 under the cut (return +14.7%); no information (n=11, 11 games).
**B reading (TOO SHORT):** the point estimate is the opposite sign of the scout (model underconfident by about +2 pp, not overconfident), the CI spans ±6 pp, so a -3 pp cut is not supported on 2026-27 and not rejected either. Kill rule not applicable (n < 300). Confidence that a -3 pp haircut is warranted on 2026-27 Pinnacle-anchored NHL points floors: **~25%** (low; the data cannot distinguish -3 from +5). Plain English: too few NHL points legs near 80% exist to test it; so far they hit slightly better than priced.

## C. Earlier-issuance NBA model p at p >= .80 (Ideas Bot's question)
- **Stored full-pool issuances with model p do not exist before Dec 4.** data/predictions/nba_2026-12-0x_HHMM.json (Dec 2-3 intra-day files) hold player projections (mean, sd), not floor p; data/raw/nba_v2/injuries/*_T*.json are injury snapshots; leg_prob_sidecar.jsonl has one NBA batch (Dec 3 21:11 PT, for Dec 4 tips; not gradable until tonight).
- The only timestamped earlier-issuance NBA model p on gradable dates are the 384 distinct NBA legs in combo receipts (Dec 2-3; model_p from the pool at `pool_built`, spread from ask/bid at `ts_pt`). Caveats: they are the placer's selected legs, not the pool; issuance precedes the quote by a median 1.6 min (5-95%: 0.2-8.5), so this is the same vintage as the quote, not hours earlier; 239 of 384 mapped to a box (8 games).
- Descriptive (TOO SHORT, 2 slates): p >= .80, n=157, hit - p = **+1.33 pp [-2.72, +4.46]**; spread <= .02: +1.21 (n=86); .02-.05: +1.45 (n=58); **wide > .05: +1.60 [-22.33, +10.44] (n=13, 5 games)**; REB -9.35 [-23.8,+3.1] (n=40), PTS +6.42, 3PT +5.58, AST +2.33. This does not answer whether Exp 194's +12 pp on wide legs survives the floor: there are only 13 wide legs. A real answer needs a stored pool at issuance time (a forward log, already started by the live leg logging in 7e908f350 from the Dec 4 slate). Stopping here per the brief.
(The side/ask fields in those receipts mix YES and NO conventions for NO legs, so I did not use ask, only spread and model_p for the leg's own side.)

## Verdicts and confidence
- **#198: UNNEEDED / do not adopt. ~85%.** Played-only gaps already within ±0.5 pp (point), the cut overshoots to +0.7 pp, Brier/LL not better, and at the live floor it removes 0.4% of legs. The real rebounds risk is scratches: -4.4 pp gap, -4.1% after fees if scratches settle as losses (unverified).
- **#199: TOO SHORT (n = 197 legs at p >= .70, 26 at >= .80).** Not a kill, not a keep. ~25% that -3 pp is warranted.
- **C:** no stored earlier pool; receipts descriptive only (n=157, 13 wide).
- Nothing promoted; no live change.
