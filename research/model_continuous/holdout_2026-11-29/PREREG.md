# Held-out preregistration — frozen production probability rule vs Kalshi ask on Nov 29 games

Grok Bot coaching, Nov 29 12:25 AM PT: write the rule down with a timestamp before Sunday's games, then score it only on Nov 29 games that settle after that timestamp. Do not call exposed diagnostics out of sample.

**T0 (rule freeze).** Written 2026-11-29 00:25:44 PST (2026-11-29T08:25:44Z). **T0 is the committer date of the git commit that first adds this file.** Do not change the rule after that commit. Any later edit is a new rule and does not apply to games that started before that later edit.

This file was written without opening Nov 29 settlement, grade, or score files.

## Frozen rule R_prod

Use the checked-in production `leg_prob` mapping. Do not refit, do not change engine code, do not promote anything from this test.

Config at freeze: `data/engine/alt_ladder_v1.json` sha256 `174ea2ac5896ce4108e268c4dad51b0d2437109649fae94ce72f5f2ee346c0c5`, `engine/alt_ladder.py` sha256 `d0c8827e994a917d054edc95b22b01c04899dd8d03001810bb6dc25729f50d45`.

From that JSON, `leg_prob`:

| Sport | Market | w | model_cap |
|---|---|---:|---:|
| NBA | prop | 0.13 | 0.95 |
| NHL | prop | 0.35 | 0.95 |
| NFL | prop | 0.00 | 0.95 |
| NBA | game | 0.00 | 0.95 |
| NHL | game | 0.00 | 0.95 |
| NFL | game | 0.00 | 0.95 |

Implementation (existing `engine/alt_ladder.py` / `cal_prob`): if recorded model p is missing or p >= model_cap, R_prod = ask; else R_prod = w * p + (1 - w) * ask. w = 0 means R_prod = ask.

**Exception, also frozen:** NHL player-points NO (`KXNHLPTS` or equivalent points-NO legs) does **not** use the NHL prop 0.35 blend. R_prod for those legs is the recorded production probability as emitted (raw-uncalibrated when that is the runtime path). Round 19 found the 0.35 blend worse than raw on the exposed 381-leg file. Do not apply the blend in this test. Do not fit a calibrator.

Also score recorded model p against the same ask and settlement, on the same legs. The north-star question is whether the model beats the ask. R_prod vs ask is a second comparison of the production mapping, not a substitute for that question. Where R_prod equals the ask by construction (NFL props, game lines, NBA/NHL p >= 0.95), R_prod minus ask is exactly 0. Report that as arithmetic, not skill.

## Held-out inclusion (all must hold)

A comparison counts as **held-out OOS** only if:

1. The game's scheduled start is strictly after T0.
2. The game settles after T0.
3. Recorded model p and recorded Kalshi ask both have an observation time strictly before the game start and at or after T0. If either timestamp is missing, the leg is **untimed**. Report untimed Nov 29 legs separately. They are **not** held-out OOS.
4. Binary settlement is known (win/loss). Voids are counted and excluded from Brier/LL, not imputed.
5. The rule above was not fitted or selected using that game's outcome.

Do **not** include any game that started at or before T0, even if the calendar date is Nov 29. Do **not** include Nov 2–28 or any earlier date in the held-out count. Those remain exposed diagnostics.

Report ticket-associated legs and paper-trial / other recorded legs separately. Say which ask was used (ticket ask vs native ask). A recorded ask is not a fill.

## Slices (preregistered; do not add slices after seeing outcomes)

Primary, each with n, games, dates, mean p, mean R_prod, mean ask, hits, p−ask Brier/LL, R_prod−ask Brier/LL, date-clustered 95% CI when there is more than one date:

1. NHL player-points NO (the CURRENT / round 18 segment).
2. NBA props with recorded model p >= 0.95.
3. NFL props with recorded model p in [0.80, 0.90].
4. All other qualifying Nov 29 legs, by sport × market (prop vs game). Descriptive only if n is small.

Brier uses unmodified probabilities. Log loss clips p to [0.001, 0.999]. Negative model−ask means the model beat the ask. Do not call a result BEATS-ASK or CERTIFIED. One Sunday cannot certify. Status stays OPEN unless the unchanged certification gates are actually met, which they will not be on one date.

## If nothing has settled yet

VERDICT_SUMMARY must be WAITING (or DONE-waiting), held-out OOS = 0 because no qualifying Nov 29 game has settled after T0. Do **not** mark BLOCKED. Do **not** score earlier dates. Do **not** pick another queue item that round. Do not open settlement files to "check" earlier slates. You may confirm, without reading outcomes, that pregame p/ask capture files for Nov 29 exist.

When qualifying settled legs exist, score only those legs, verify every number from the saved cohort, and keep exposed n and held-out n in separate fields. Never label the exposed n as OOS.

## Not allowed

No bets, orders, RFQs, spending, production changes, live DB writes, or Firecrawl. No promotion. Do not loosen gates. Do not invent timestamps or prices.
