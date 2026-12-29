# Wave21 W4 — NHL points-under joint dependence

Slate: 2026-10-28 PT. PAPER / offline analysis; no orders or admissions. Source audit evaluated 2026-10-28T21:42:58.603988+00:00. These are saved candidate observations, not refreshed quotes or verified rosters.

Source: `research/loop_runs/confident_picks_wave19_2026-10-28/W4_CANDIDATES.json` (SHA-256 `b605c038f3649fc5be1c389555b1ad27cae3738bf686b6f852bfa13780b052db`). Read alongside `CLARIFICATION_MODEL_PCT.md`, `joint_dependence.py`, and `picks_view.py` (`dependencies`, `sensitivity`).

## Candidate universe and unchanged gates

Section A contains 27 observations: 26 NHL points unders and one NBA leg excluded here. The 26 NHL rows are distinct ticker/side contracts across four event IDs. All fail ONLY starter/confirmed-lineup evidence. OUR `model_p` is used below; market mid, ask and implied probability are not model confidence. Source probabilities are labeled raw-uncalibrated. Player/game identities are inherited from the audit and still require roster validation.

Admission remains model_p ≥ 0.89, 0 < ask ≤ 0.90, model_p − ask ≤ 0.15, plus confirmation and every existing role, NBA, compatibility and risk gate. No confirmations are synthesized. These calculations do not turn candidates into admitted HC tickets.

## Naive joint and illustrative same-game sensitivity

Independence is the product of OUR marginal probabilities. For sensitivity only, use the same shared-game Gaussian construction as `picks_view.sensitivity`: Z_i = sqrt(rho) G_game + sqrt(1−rho) E_i; hit when Z_i < Phi_inverse(p_i). Distinct games have independent factors. Here deterministic SciPy quadrature integrates the shared factor over [−10,10] (absolute tolerance 1e-10), avoiding Monte Carlo noise. Rho is latent normal correlation, not measured hit correlation. Values 0.20 and 0.50 are assumptions, not fitted estimates, confidence intervals, or approved joint probabilities.

| Game / event ID | Legs | Independent all-hit | Assumed rho .20 | Assumed rho .50 | Marginal-only joint bounds |
|---|---:|---:|---:|---:|---:|
| Philadelphia Flyers @ Washington Capitals / 401892596 | 3 | 77.80% | 79.16% | 81.82% | 75.98%–89.49% |
| Toronto Maple Leafs @ Seattle Kraken / 401892599 | 9 | 58.71% | 64.76% | 73.55% | 48.49%–90.79% |
| New Jersey Devils @ Colorado Avalanche / 401892598 | 7 | 58.14% | 63.75% | 72.12% | 47.87%–91.05% |
| Calgary Flames @ Edmonton Oilers / 401892597 | 7 | 61.20% | 66.23% | 73.90% | 52.72%–90.45% |

Whole-game groups above are exposure diagnostics, not proposed tickets (some exceed HC ticket size). Bounds are Frechet bounds conditional on trusting the marginals, not statistical uncertainty intervals.

Illustrative 2–4 leg subsets, selected by descending model_p within each game (candidate ID breaks ties); this is a reproducible sensitivity selection, not a recommendation:

| Game | Candidate IDs / players | Independent | rho .20 | rho .50 |
|---|---|---:|---:|---:|
| PHI@WSH (2) | 5037 Matvei Michkov; 5026 Trevor Zegras | 86.93% | 87.34% | 88.31% |
| PHI@WSH (3) | 5037 Matvei Michkov; 5026 Trevor Zegras; 5040 Jordan Kyrou | 77.80% | 79.16% | 81.82% |
| TOR@SEA (2) | 5085 Gavin McKenna; 5099 Auston Matthews | 93.57% | 93.72% | 94.14% |
| TOR@SEA (3) | 5085 Gavin McKenna; 5099 Auston Matthews; 5066 William Nylander | 90.42% | 90.84% | 91.89% |
| TOR@SEA (4) | 5085 Gavin McKenna; 5099 Auston Matthews; 5066 William Nylander; 5088 Easton Cowan | 85.63% | 86.56% | 88.60% |
| NJ@COL (2) | 5124 Luke Hughes; 5118 Nathan MacKinnon | 88.68% | 89.02% | 89.84% |
| NJ@COL (3) | 5124 Luke Hughes; 5118 Nathan MacKinnon; 5126 Luke Evangelista | 82.79% | 83.76% | 85.83% |
| NJ@COL (4) | 5124 Luke Hughes; 5118 Nathan MacKinnon; 5126 Luke Evangelista; 5128 Jesper Bratt | 76.20% | 78.12% | 81.72% |
| CGY@EDM (2) | 5202 Evan Bouchard; 5188 Matvei Gridin | 90.82% | 91.07% | 91.71% |
| CGY@EDM (3) | 5202 Evan Bouchard; 5188 Matvei Gridin; 5184 Morgan Frost | 85.62% | 86.37% | 88.05% |
| CGY@EDM (4) | 5202 Evan Bouchard; 5188 Matvei Gridin; 5184 Morgan Frost; 5200 Joel Farabee | 80.35% | 81.82% | 84.75% |

One-per-game four-leg comparison: 5037 Matvei Michkov; 5085 Gavin McKenna; 5124 Luke Hughes; 5202 Evan Bouchard. Independent joint = 82.67%; the same-game-only construction leaves it unchanged at both rho settings. Cross-game model error can still be shared.

## Correlation caution and paper handling

Low scoring pace, fewer power plays, goalie performance and suppressed team scoring can move several unders together. A high-scoring game can cause clustered failures. Teammates may share a goal through scorer/assist points; competition for opportunities can also offset dependence. The sign and strength vary by players, lines and teams; “all unders” does not establish a calibrated positive rho. Positive dependence can raise all-hit probability relative to independence while also clustering losses. It is not an automatic conservative haircut or a reason to increase stakes.

`joint_dependence.game_key` groups by league and event ID; unknown events do not imply a shared game. `factor_exposure` counts overlapping stake once per ticket/factor; it does not estimate correlations. Its existing warning uses total game-leg occurrences > max_game_legs (default 3), whereas max_in_ticket records the within-ticket concentration. That flag does not guarantee a warning at two same-game legs. `picks_view.dependencies` already identifies two or more same-game legs and shared under direction.

For paper review, flag every ticket with ≥2 legs sharing a known (league, event_id), retain the independent number explicitly as naive, and show any rho scenario as UNVALIDATED. Spread paper exposure across games when comparing constructions; do not infer diversification from different player names alone. No HC warning code or gates were changed in this documentation-only task. Recheck fresh contract-side asks, player identity, lineup confirmation and all existing gates before any future admission.

Validation: asserted 26 unique ticker/side contracts, four games, confirmation-only failures and all numeric admission inequalities against the saved audit; calculated products and quadrature sensitivities directly from model_p. No live database writes.
