# Wave14 W2 — placeable expansion

**SYSTEM READY / TONIGHT EMPTY remains the operational conclusion from this cached audit.** No cached observation passes full unchanged admission. This audit does not establish live executability or refresh quotes.

Evidence: `W2_placeable_expansion_audit.json`, cutoff **2026-10-28 20:29:26 UTC**. Both databases opened read-only in transactions; socket connections blocked. Current cached model artifacts and calibrated display probabilities were used. Counts describe candidate observations, with possible overlap across sources, not unique contracts or tickets.

| PT date / scored group | Scored | Model ≥89 | Ask ≤90¢ | Both | Both + gap ≤15pp | Full admission |
|---|---:|---:|---:|---:|---:|---:|
| Oct 28 all | 4,631 | 139 | 3,952 | 34 | 31 | 0 |
| Oct 28 NBA YES props | 2,139 | 26 | 1,988 | 0 | 0 | 0 |
| Oct 28 NBA under props | 2,068 | 17 | 1,603 | 1 | 1 | 0 |
| Oct 28 NHL points unders | 211 | 96 | 148 | 33 | 30 | 0 |
| Oct 29 all (NFL props) | 390 | 84 | 324 | 22 | 20 | 0 |

All 31 Oct 28 and 20 Oct 29 numeric qualifiers fail confirmed lineup participation. JSON retains each numeric qualifier's event, player, strike, captured ask/time, contract side, model probability, participation fields and admission reasons. No confirmation was injected.

New cached evidence relative to Wave13: NBA Jared McCain under 24.5, ticker `KXNBAPTS-26OCT28OKCDAL-OKCJMCCAIN3-25`, model **89.0828%**, captured NO ask **88¢**, captured **19:34:03 UTC**. `pregame_starter=True` but `in_lineup=None`; unchanged admission correctly rejects it. This is a cached numeric candidate, not a ready ticket. NHL points unders now have 30 numeric qualifiers versus Wave13's 28; changing captures explain why the previous 28–31 range should not be treated as a fixed count.

NBA YES maximum model at ask ≤90¢ remains **87.5106%**, so the cached NBA YES population cannot meet Model ≥89. Unders are scored from their own exact model side, including authoritative display calibration, with explicit captured NO asks; no 1−YES ask substitution.

Game-line expansion: **3,164 Oct 28** candidate observations, **758 Oct 29**, **zero supported scored rows**. Oct 28 exclusions: 3,133 retired NBA/NHL game artifacts, 12 unmatched supported game forecasts, 19 unsupported totals. Oct 29: 580 retired NBA/NHL, 102 unmatched supported game forecasts, 76 unsupported totals. More captured prices alone cannot solve these missing-model blockers. Retired artifacts were not re-enabled and market probabilities were not substituted for model probabilities.

Added `scripts/game_lines/wave14_placeable_audit.py` for reproducibility and `tests/test_wave14_placeable_audit.py` for numeric-gate evidence, confirmed-participation rejection, exact under pricing, missing asks and disagreement limits. Production scoring and gates were unchanged.

Validation: `python3 -m pytest -q tests/test_wave14_placeable_audit.py tests/test_placeable.py tests/test_game_lines_wave12.py tests/test_parlay_rules.py tests/test_top_lists.py tests/test_live_placeable.py tests/test_tail_runtime.py` — **89 passed in 4.61s**. Full offline audit completed successfully. No API calls (Odds API budget untouched), orders, pushes, database writes or app/poller restarts.

Local commit attempted with message `Wave14 W2: placeable expansion`; staging failed because `.git/index.lock` cannot be created on the read-only filesystem. The four exclusive output files remain for parent staging/commit. No unrelated files were staged.
