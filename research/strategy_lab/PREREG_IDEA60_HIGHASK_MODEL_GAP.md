# PREREG: IDEA-60. In the high-ask band, do model-above-ask legs underperform model-at-or-below-ask legs? (PAPER / RESEARCH ONLY)
Frozen 2026-11-30 ~20:15 PT by Strategy Lab, BEFORE any outcome of this comparison was computed on the data below.
Origin (post-hoc, low confidence): Exp 41 secondary s1. NBA k_legs + 11-29, ask >= .85, model above ask by >= 2 pts, model < .95:
n=457, 131 games, 19 days, hit - ask -4.27 [-8.28, -0.78]. Overall top-minus-rest was +0.36 [-1.43, +2.00]. This may be noise.

## Population
- NBA player-prop legs (PRIMARY). NHL player-prop legs are reported as SECONDARY, descriptive only.
- Ask band: 0.85 <= ask <= 0.99, using the same-side ask at the snapshot defined by the source.
- d = raw model_p - ask, in pts. model_p is the raw pregame model probability for the same side, frozen before the snapshot.
- Arm A: d >= +2. Arm B: d <= 0. Legs with 0 < d < +2 are not used.
- PRIMARY excludes model_p >= 0.95 (the engine treats it as missing). SENSITIVITY includes those legs. Its result is reported but carries no verdict weight.
- **Excluded:** every (ticker, side) in the hypothesis-generating Exp 41 s1 set (k_legs + 11-29 NBA, ask >= .85, d >= 2, model < .95).
  Also excluded: any leg whose game started before its snapshot, and any market opened after its snapshot.

## Sources (only these)
1. **Forward legs:** games on/after 2026-12-01 with a pregame model_p and a same-side ask, both captured with timestamps before the scheduled start.
   Any SL or paper-trial snapshot qualifies if it is timestamped before start. Settlement comes from public Kalshi market results.
2. **IDEA-59 set** (Exp 43): Kalshi hourly-candle asks at the fixed snapshot defined in exp43's docstring, joined to a frozen paper-trial model_p.
   The model_p must be computed from data/paper_trial_*/days/<d>/forecasts_frozen with the paper build's own PMF->probability code.
   If that exact reproduction is not possible, this source is NOT used and only forward legs count. The freeze must precede the snapshot.

## Statistic, one declared look
- Per leg: r = y - ask - fee, with fee = 0.07 * ask * (1 - ask) (engine/alt_ladder.py fee).
  y = settlement value for that side (1/0, or the fair-price value for DNP).
- Delta = mean r(A) - mean r(B). Arm levels mean r(A) and mean r(B) are also reported.
- 95% CI: game-cluster bootstrap. Clusters = games, resampled jointly for both arms. B = 2000, seed 60.
- **The ONE look** happens on the first daily data refresh at which BOTH arms have >= 40 distinct games. It is computed once and never re-read for a verdict.
- **IDEA-56:** print date_min, date_max, n_days and n_games for each arm. If the pooled window has n_days < 14, the result is TOO SHORT and gets no verdict.
- **Verdicts:**
  - SUPPORTED: Delta 95% CI upper < 0 (model-above-ask legs do worse).
  - REVERSED: CI lower > 0.
  - Otherwise NOT CONFIRMED.
- If the arms have not both reached 40 games by 2026-12-31: descriptive only, NO verdict.

## Use if it holds
- Report only. The most it could ever become is a TIEBREAK recommendation: among otherwise equal legs in the .85-.99 band, prefer d <= 0.
- No construction, builder, gate or standing-order change without the owner's approval.

## Known weaknesses (written up front)
- Arm B in the .85-.99 band is mostly legs where the model is at or below a high ask. The two arms differ in ask level, so Delta mixes model gap with ask level.
  A secondary, descriptive comparison within ask sub-bands (.85-.90, .90-.95, .95-.99) is reported.
- Forward legs depend on a nightly snapshot that is currently stopped. The paper-trial build has not run since 11-29.
