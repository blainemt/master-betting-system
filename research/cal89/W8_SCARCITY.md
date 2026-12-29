# NBA scarcity and NHL under quality — NOT-READY

Offline, read-only cached reconstruction for 2026-10-28 at 19:00 UTC. All 4,486 scored rows are retained in `w8_scarcity.json`, including full maximum rows and added counterfactual rows. This is a pregame supply diagnostic, not live-estimator validation or executable quotes. No network rescan, orders, commits, pushes, or production threshold changes.

The original board kept just 50 near misses. We reconstructed the full universe using `engine.placeable.build` with read-only master/snapshot connections and an in-process collector. Current model artifacts are used: the archive and reconstruction both have 4,486 scored rows, 137 model≥89 rows and 3,799 asks≤90, but their model≥89/ask≤90 intersections differ (32 vs 31). Thus these are reconstruction results, not an immutable replay of all original model states. Captures are limited to the board timestamp; local model artifacts may have changed. Overlapping strikes/players are not independent evidence.

| Reconstructed cohort | Scored legs | Ask≤90 n | Model≥89 n, all prices | Max model at ask≤90 | Numeric pass, gap .15 | Numeric pass, gap .20 | Full leg admission .15 / .20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 4,486 | 3,799 | 137 | 99.5056% | 28 | 31 | 0 / 0 |
| NBA PROP YES | 2,081 | 1,927 | 26 | 87.5106% | 0 | 0 | 0 / 0 |
| NHL PROP under (all are points here) | 212 | 145 | 97 | 99.5056% | 28 | 31 | 0 / 0 |

Numeric pass requires model≥.89 and ≤1, ask>0 and ≤.90, model−ask≤cap. Full leg admission additionally preserves every other current `parlay_rules.admit` gate; no ticket/combo count or freshness claim follows. YES rows from the standard producer omit contract_side and carry selection=over; explicit NO rows carry selection=under. Tests cover this producer convention.

NBA's maximum is Klay Thompson threes over 0.5: raw 93.1350%, served 87.5106%, ask 90¢, `book_strike` calibration. NHL's maximum is Connor McDavid points under 3.5: raw and served 99.5056%, ask 90¢, `raw-uncalibrated`. These are different statistical treatments, so the larger NHL number does not demonstrate superior reliability.

The structural explanation has two parts. `top_lists.model_prob` reads each exact strike from a player PMF; `_row` then applies `tail_runtime.adjust`, including calibration and play probability. Lower over strikes increase both win probability and market price. In this NBA cohort, all 26 model≥89 YES legs cost above 90¢; the 1,927 affordable strikes top out below 89. Empirically, NBA YES served model and ask have Pearson correlation 0.8555 across all 2,081 strikes (descriptive and correlated). This is market tracking in observed prices, not proof that ask is directly used as a model input.

Crucially, these reconstructed NBA YES rows use `book_strike` (1,885) or conservative proxy maps (196), with **zero market_blend rows**. The direct no-vig market blend exists when an exact-strike consensus is available: logit(p_cal)=a·logit(p_raw)+b·logit(p_market)+c. NBA fitted a ranges .044–.177 and b .876–1.057, which can make that path track markets strongly, but it is not the active explanation for this cached cohort. Here the operative mechanism is calibrated PMF compression plus expensive easy strikes. A wide gap cap cannot create NBA rows above 89 when the affordable maximum is 87.51%.

All 212 NHL unders retain raw, uncalibrated probabilities. This produces high tail numbers at lower asks, but also exposes disagreement and calibration risk. The prior exact-contract audit (`W7_NHL_UNDERS.md`, `w7_nhl_unders.json`) found 18/19 pregame model≥89 points unders won (94.7%; Wilson 95% 75.4–99.1%; mean model 95.3%), spanning only two games on one date. None met the priced joint .89/.90/.15 filter. It supplies no outcome evidence for the newly surviving priced cohort, and no NHL live outcomes are available in the local scans/finals audit.

Counterfactual only: cap .20 adds **3 numeric legs, 0 fully admitted legs**, all NHL points unders:

| Player | Under line | Model | Ask | Model−ask |
|---|---:|---:|---:|---:|
| Leon Draisaitl | 2.5 | 96.9999% | 79¢ | 17.9999 pp |
| Connor McDavid | 2.5 | 96.9403% | 79¢ | 17.9403 pp |
| Cole Knuble | 0.5 | 94.0662% | 76¢ | 18.0662 pp |

All three still fail confirmed starter/lineup evidence. Their probabilities and prices are reconstructed cached values; no expected profits or additional placeable tickets are asserted. The research helper removes only the existing gap rejection and independently applies .20 while retaining other admission failures. It never assigns to the production constant.

**Overall NOT-READY for confident live picks.** Scarcity is structural for NBA; raw high NHL tails are insufficiently validated in the actual priced cohort. Earlier live evidence in `W4_CONFIDENCE_2026-10-28.md` also fails to substantiate 89% confidence (original live props 77.3%, n=75; retrospective v2 priced subset 70%, n=10). Promotion requires independently frozen, prospective live estimates and outcomes across dates, with real price, lineup and freshness evidence under unchanged rules. A research cap increase fixes neither admission evidence nor model quality.

Reproduce: `python3 -m research.cal89.scarcity` (read-only databases; writes only research JSON). Tests: `python3 -m pytest -q tests/test_cal89_scarcity.py tests/test_cal89_nhl_unders.py tests/test_cal89_report.py`.
