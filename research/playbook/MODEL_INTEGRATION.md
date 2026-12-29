# Model integration — the playbook IS the model's working perspective

Created Nov 24 2026 ~9:35 PM PT after Blaine: *"that's where the model comes in. you take all of this into account and form your own perspective that works."*

Every playbook claim maps to a concrete model **feature** (changes a probability), **rule** (changes which bets/tickets are allowed or how they execute), or **exclusion** (a feature we deliberately keep out). The model is judged only by out-of-sample results; a claim's status and its pipeline state move together.

## The OOS promotion gate (nothing enters the live pipeline without it)
A claim's feature/rule becomes LIVE only when ALL hold:
1. Claim status is CONFIRMED in PLAYBOOK.md under its CLAIMS_TESTS.md prereg (validation AND sealed holdout, same sign, BY/BH-corrected, game-clustered).
2. **Probability features:** adding the feature to the market-anchored blend (Kalshi price as base; `engine/alt_ladder.py` Benter blend) improves OOS log-loss AND Brier vs the blend without it, game-cluster 90% CI excluding 0, on ≥20 games of the sealed holdout.
3. **Edge-producing rules / cells:** existing gates — alt_ladder cell test (ROI>0 at ask + fee + 1¢, Bonferroni p<0.0083, Brier beats ask, ≥20 games) for leg cells; forward sizing gate (≥40 games, 90% LCB > 0) before any stake above $1 experiments (GROWTH_PLAN).
4. **Risk-reducing rules / exclusions** (they only remove bets): may go LIVE once CONFIRMED, provided a shadow re-run shows they do not lower OOS ROI on the holdout.
5. Wiring change is committed locally with the claim ID in the message, logged in this table, and the pipeline still passes its own tests. Never edit the recorder, :8787 app, stall_watchdog, forever2/watchdog or the mass_search daemon to do it.
Demotion: a LIVE feature whose claim later fails a fresh holdout goes back to SHADOW the same round.

Pipeline states: **LIVE** (in the decision path now) · **WIRE_PENDING** (claim CONFIRMED, wiring/verification not done) · **SHADOW** (computed and logged, never used to bet) · **SPEC** (feature-test spec only; claim OPEN) · **EXCLUDED** (claim REFUTED; feature kept out on purpose) · **PROCESS** (research-method rule, not a model input).

## Claim → feature/rule map (v1)
| Claim | Status | Kind | Feature / rule (where) | Test | Pipeline state |
|---|---|---|---|---|---|
| C1.1 mid is the forecast | CONFIRMED | feature | Kalshi mid/ask is the base probability; model enters only as a residual (alt_ladder Benter blend, data/engine/alt_ladder_v1.json) | NBA-EDGE §1 | LIVE |
| C1.2 taker loss = immediacy | CONFIRMED | rule | Leg must beat ask + fee + 1¢ at calibrated prob (alt_parlay_build qualifying rule) | NBA-EDGE, PAPER | LIVE |
| C1.3 efficiency ∝ repetition | OPEN | feature | `series_maturity` prior-width input | T-C1.3 | SPEC |
| C1.4 FLB on NBA game alts | OPEN | feature | `rung_depth_flb` bias term; NO-side watch | T-C1.4 | SHADOW (shadow_gameline_no.py) |
| C1.5 deep NO free money | REFUTED | exclusion | No deep-NO 90–98¢ stacking rule | GROWTH | EXCLUDED |
| C1.6 maker beats adverse selection | OPEN | rule | `execution_mode=maker_at_mid` | T-C1.6 (nba_maker) | SPEC |
| C1.7 RFQ haircut by multiple | CONFIRMED | feature | Fill haircut h(multiple) in ticket EV (engine/combo_haircut.py) | GROWTH, LEDGER | WIRE_PENDING (verify builder EV uses it) |
| C1.8 spread width | OPEN | feature | `spread_width × gap` interaction | T-C1.8 | SPEC |
| C2.1 overconfident extremes | CONFIRMED | rule | Never use raw model %; calibrated, market-anchored only | MASS sims | LIVE |
| C2.2 big gap = missing info | CONFIRMED | rule | Gap ≥8 pts above market → FADE/drop (engine/gap_trust.py; standing order) | HYPLEDGER | LIVE |
| C2.3 error lives in selection | CONFIRMED | feature | Selection-aware shrink of selected legs toward market | UNDERSEL, TAILCAL | WIRE_PENDING (blend weight ~0 already makes it near-moot) |
| C2.4 model adds 0 beyond price | CONFIRMED | feature | Model residual weight = fitted OOS value (currently ~0) | NBA-EDGE, ALT-LADDER | LIVE |
| C2.5 model leads price drift | OPEN | rule | `early_gap_signal` → maker timing only | T-C2.5 | SPEC |
| C2.6 receipt timestamps only | CONFIRMED | rule | Feature store accepts scraped signals only with our receipt time ≤ decision time | fc_signals_nba R1 | WIRE_PENDING (enforce in feature_store) |
| C3.1 NBA same-game rho≈0 | CONFIRMED | feature | Independence for NBA prop pairs; never credit negative rho | SGCORR, ALT-LADDER | LIVE |
| C3.2 NHL under clustering | OPEN | feature | `pair_rho[sport,stat,side]` | T-C3.2 | SPEC (risk rule max 1 NHL under/game is LIVE meanwhile) |
| C3.3 parlays compound cost | CONFIRMED | rule | Ticket EV computed from leg edge × haircut; no ticket when EV<0 | MASS, LEDGER | LIVE (PLACE NOTHING default) |
| C3.4 same-game joint bonus | OPEN | feature | `same_game_bonus[k]` | T-C3.4 | SPEC |
| C3.5 alting creates edge | REFUTED | exclusion | No "alt down = safer = +EV" assumption; rung must still beat ask+fee | ALT-LADDER | EXCLUDED |
| C3.6 NFL game alts underpriced | OPEN | rule | Promote `nfl|game` cell | T-C3.6 | SHADOW |
| C3.7 optimal length 1 w/o edge | CONFIRMED | rule | Length n chosen to max EV with h(n); singles when no promoted leg edge | arithmetic on GROWTH | WIRE_PENDING |
| C3.8 ladder-constraint arb | REFUTED | exclusion | No arb scanner in live path | R163 | EXCLUDED |
| C4.1 stale ladders after news | REFUTED | exclusion | No "bet into stale quote" rule | NBA-EDGE (a) | EXCLUDED |
| C4.2 usage redistribution priced | CONFIRMED | feature | Injury-usage adjustment kept OUT of the blend (TEST p=0.47) | ALT-LADDER | LIVE (as exclusion) |
| C4.3 follow steam / fade drift | REFUTED | exclusion | No steam/drift rule | NBA-EDGE (f) | EXCLUDED |
| C4.4 fade/follow public | REFUTED | exclusion | Public % only as a candidate input, weight 0 | NBA-EDGE | EXCLUDED |
| C4.5 good week = prices | CONFIRMED | process | Grade any picker vs expected wins at entry prices | BLAINE-NFL | PROCESS |
| C4.6 cash-out = variance tool | OPEN | rule | `exit_policy` | T-C4.6 (nba_cashout) | SPEC |
| C4.7 media picks unpriced | OPEN | feature | `media_pick_follow/fade` | T-C4.7 | SPEC |
| C4.8 NFL home ML loses vs price | CONFIRMED (book data) | feature | `nfl_home_ml_bias` — must re-pass gate on Kalshi prices | BLAINE-NFL H1 | SPEC (Kalshi gate pending) |
| C4.9 trend decay | OPEN | prior | Classic-trend inputs start at weight 0 | T-C4.9 | SPEC |
| C5.1 b2b/rest fade | REFUTED | exclusion | No rest-fade rule | NBA-EDGE (c) | EXCLUDED |
| C5.2 streak/revenge/division | REFUTED | exclusion | None | NBA-EDGE | EXCLUDED |
| C5.3 late-released info (refs) | OPEN | feature | `ref_crew_pace`, `ref_crew_fouls` | T-C5.3 | SPEC |
| C5.4 travel/workload | OPEN | feature | `travel_load`, `workload_3g` in minutes model | T-C5.4 (nba_human) | SPEC |
| C5.5 low-threes overpriced | OPEN | feature | `threes_low_rung` bias | T-C5.5 | SPEC (risk rule "drop threes rung if model 5+ pts below ask" LIVE) |
| C6.1 $1M unreachable now | CONFIRMED | rule | Stakes stay at $1 experiments until a gate passes | GROWTH | LIVE |
| C6.2 constraint = edge, count, depth | CONFIRMED | rule | Size by depth and independent bet count, not Kelly alone | GROWTH | LIVE |
| C6.3 displayed multiple overstated | CONFIRMED | rule | Report filled (not posted) multiple and haircut-adjusted joint to Blaine | GROWTH, LEDGER | LIVE |
| C6.4 P5 NFL prop NO edge | OPEN | rule | Promote `nfl_prop_no_15_60` cell | T-C6.4 (R127) | SHADOW (forward test) |
| C7.1 taker cost shifts null | CONFIRMED | process | Report expected-vs-observed discovery counts every pass | NBA-EDGE, MASS | PROCESS |
| C7.2 game is the unit | CONFIRMED | process | Game-clustered inference everywhere | NBA-EDGE | PROCESS |
| C7.3 mid-relative search | OPEN | feature | `cell_mid_bias` (maker path) | T-C7.3 | SPEC |
| C7.4 capture is the bottleneck | CONFIRMED | process | Compute priority: receipt-timestamped capture and fills | LANES, CALBOARD | PROCESS |

## Integration step for the Codex lane (every playbook_claims round)
1. For each claim whose status changed this round: update this table and claims.json.
2. CONFIRMED + gate passed → wire the feature/rule into the decision path (engine/*.py, data/engine/*.json, scripts/alt_parlay_build.py), add a test, commit with the claim ID. Otherwise mark WIRE_PENDING with the missing gate item.
3. REFUTED → ensure the feature is not in the live path (EXCLUDED).
4. OPEN → keep the SPEC current; implement the feature computation in SHADOW so the test can run on forward data.
5. Each round report the model's current OOS scorecard: blend vs Kalshi log-loss/Brier on the newest sealed days, and paper ROI of LIVE rules at ask+fee.

| C7.228 sports-stat semantic mapping | OPEN | rule | Versioned schema + native settlement verification | T-C7.228 (round_228/PLAYBOOK_CLAIM_PREREG.md) | SPEC |

- **MC24-DISPLACEMENT: OPEN, not wired.** A shared optimizer may propagate a sport-specific calibration change into other sports; the round 24 evidence is exposed and does not support a production change. See `research/model_continuous/round_24/COACH_AS_BLAINE.md`.

| MU-20261204-ISO Chronos isotonic | OPEN | feature | Frozen historical isotonic mapping of Chronos-2; sidecar `shadow_isotonic_p` | model_upgrades_2026-12-04 exposed diagnostic; forward sealed Kalshi gate pending | SHADOW |
| MU-20261204-MIX Chronos/market | OPEN | feature | 50/50 logit mix of Chronos-2 and observed ask; sidecar `shadow_market_ask_blend_p` | model_upgrades_2026-12-04 exposed sportsbook diagnostic; ask variant and sealed Kalshi gate pending | SHADOW |
| MU-20261204-LGB LightGBM | OPEN | feature | Historical Chronos, old C1, sportsbook consensus and basic context | model_upgrades_2026-12-04; live-equivalent feature capture and sealed Kalshi gate pending | SPEC |
