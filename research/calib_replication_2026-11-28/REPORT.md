# Replication of Strategy Lab calibration claims (commit d9238f060) — Model Researcher, Nov 28 2026

Verdict: **replicates; promoted into the live alt-ladder builder (engine/alt_ladder.py + data/engine/alt_ladder_v1.json).**
This is probability hygiene, not an edge. Builder `promoted` cell list is still empty (SHADOW only); no bets, no live DB/daemon touched.

Method: paper-trial leg grades (pregame-frozen model p, ask at freeze, settled result), forward-in-time only: expanding window
(train nights < t, test night t, >=5 train nights) and 70/30 chronological split; night-cluster bootstrap CIs (2000 draws, seed 20261128).
Own scripts: `replicate.py` (calibration), `real_legs.py`/`real_game_family.py` (real tickets), `haircut.py` (RFQ).
Independent Codex rebuild from raw files: `codex/RESULTS.md` (different row selection: favorite-side only, receipts cross-checked).

## Leg Brier, raw model minus ask (positive = model worse), forward tests, pick-side legs
| sport | mine (expanding) | mine chrono 70/30 | Codex | Strategy Lab (LONO) |
|---|---|---|---|---|
| NBA (all props; n=17.6k eval) | +0.0063 [+0.0043,+0.0088] | raw .1709 vs ask .1661 | +0.0056..+0.0109 CI excludes 0 | +0.0061 |
| NHL (all props) | +0.0010 [-0.0008,+0.0026] ~ tie | .1568 vs .1558 | -0.0006..+0.0033 spans 0 | ~0 |
| NFL (props+games, only 2 expanding nights) | +0.0223 [+0.0050,+0.0308] | .1842 vs .1622 | +0.0118..+0.0361 | +0.0266 |
Real legs (1,509 graded, 19 dates): NBA +0.0087 [+0.0041,+0.0132]; NHL +0.0005 [-0.0023,+0.0027]; NFL +0.0246 [+0.0064,+0.0471]. Matches.
Log loss ranks identically everywhere.

## Fixed blends vs ask (Brier diff, negative = better than ask)
NBA 0.13/0.87: -0.00005 [-0.00027,+0.00022] (chrono: .16577 vs ask .16605). NHL 0.35/0.65: -0.00013 [-0.00073,+0.00045]. NFL ask-only: 0 by construction;
fitted NFL blends are slightly WORSE than ask (+0.0006 to +0.0028). So the blends are statistically indistinguishable from the ask: they beat the raw
model by ~0.006 (NBA) / 0.001 (NHL) / 0.022 (NFL), but add no detectable skill over the ask. Real-leg numbers agree (NBA blend +0.0001 vs ask).
Calibration slope (forward): NBA raw 0.88, ask 1.01, blend 1.03; NHL raw 0.95; NFL raw 0.94.

## Weight stability
NBA best linear weight: expanding folds 0.06-0.16 (mine), 0.00-0.10 (Codex), LONO 0.11-0.15; 0.13 is at the upper end of a range that includes ~0.
NHL: expanding 0.25-0.68 (early folds noisy, settles ~0.3), LONO 0.25-0.48; Codex 0.13-0.73. 0.35 is plausible but unstable and immaterial.
NFL: 0.07-0.20 expanding (2 folds), LONO 0.04-0.16; ask-only is consistent. Conclusion: "model weight small, ask dominates" is stable; exact weights are not.

## Production blend being replaced was worse than the ask
Legacy alt_ladder_v1 blend (fit on slates < Nov 9), tested on nights >= Nov 10: NBA +0.0065 Brier vs ask (CI +0.0053..+0.0079), NFL props +0.0057, NFL games +0.0089;
its market-only Platt fallback is also worse than the raw ask for NBA props (.1726 vs .1673) and NFL props. On the same paper legs the legacy cells would have
qualified 12,559 NBA legs (hit 77.8% vs mean ask 79.2%, ~-3% per leg after fee) and 232 NFL legs (-2%). The promoted rule qualifies 1 NBA and 100 NHL legs (NHL hit 88.0% vs ask 81.4%, 14 nights; in-sample-ish, not claimed as edge).

## NBA 95%+ and NFL 80-90%
NBA model >=.95: n=179, 14 nights, hit 60.3%, mean model 99.2%, mean ask 60.4% (143 legs have model >=0.999999, 65 lost). Replicates exactly. Treating them as missing (-> ask) improves NBA Brier 0.0018 [-0.0033,-0.0004] and fixes it.
NFL .80-.90: n=407, hit 71.7% vs model 85.0%, ask 72.3% -> confirmed overconfident; the ask-only rule fixes it (Brier -0.0052 across all NFL legs; Codex same).
Real tickets differ: NBA >=.95 real legs hit 90% (n=50) vs ask 87.9% - those were pre-filtered to high asks; still model 97% is overconfident.

## Haircut (maker quote / posted payout), 164 RFQs, 25 dates
ln(ratio) = 1.035 - 0.329 ln(posted): 0.47x per 10x posted (date-cluster CI 0.33-0.72x); Strategy Lab 0.51x (with leg-count/one-per-game controls). Codex strict sets: 0.46x-0.53x.
Chrono 70/30 (cut Nov 20, test n=51): MAE 0.283 fit vs 0.344 flat median (SL .288 vs .357). Other cuts 50-80%: fit beats flat every time (0.17-0.25 vs 0.32-0.36).
Caveats: expanding-by-date improvement is smaller (0.268 vs 0.285); early-cut fits over-predict the ratio by 0.14-0.20 (later quotes got worse); median ratio 0.63. Selected sample (mostly placed RFQs), ratio is the filled quote.
Medians by posted bin: <20x 1.00, 20-100x 0.84, 100-1000x 0.69, >=1000x 0.29 (fit slightly pessimistic in 100-1000x).

## Not promoted (as instructed)
One-leg-per-game fill advantage; real-leg 0.90-0.95 lead. Not re-endorsed; the haircut model has no one-per-game term.

## What changed (promotion path = alt-ladder params + builder code)
- `data/engine/alt_ladder_v1.json`: new `leg_prob` (nba|prop w=.13, nhl|prop w=.35, nfl|prop/game w=0, nba|game w=0, nhl|game w=0; model_cap .95) and `haircut` (a=1.0353, b=-0.329, cap 1.0). Legacy `blend`/`market_only` kept for rollback (delete `leg_prob`/`haircut`).
- `engine/alt_ladder.py`: `cal_prob` uses leg_prob (model >=.95 or missing -> ask); `haircut_ratio`; `build()` uses fitted haircut instead of flat 0.90 when no explicit `fill`.
- `scripts/alt_parlay_build.py`: reports posted multiplier and haircut ratio. `tests/test_alt_ladder.py`: 3 new tests (13 pass; engine_core too).
Game-line cells use ask-only: the paper trial has NO NBA/NHL game-line legs (props only), so the blend weights were not tested on game lines; real NBA game-line legs (n=263) show raw worse than ask by +0.0093 [+0.0012,+0.0261], NHL game +0.0021 (n=99).

## Caveats
- NBA/NHL evidence is props only; game-line weights are untested (hence ask-only). NFL has just 7 nights (2 expanding folds).
- Gains of the blend over ask are within noise; do not read this as an edge. With p ~ ask, the "model above ask" filter selects almost nothing - that is the honest result.
- Other consumers of raw/other probabilities NOT rewired: picks.py + data/iteration/registry.json (models/iterate.py gate), engine/cal_blend.py (live:false), calibration_registry (fail-closed), daily_plan.py/best20.py. Only the Kalshi alt-parlay builder path was promoted.
- Paper-trial nights are not independent of real tickets; ask includes the spread.
