# Look-ledger rules (updated 2026-12-04 5:36 AM PT)

Paper only. These rules bind forever2, one-off Codex jobs, and any other look registration under `research/codex_manager/look_ledger/` or `research/model_continuous/look_ledger/`.

## 3-look cap is per hypothesis family, across all windows

A **hypothesis family** is `sport × target × feature idea` (for example: NBA × game-winner × Elo/form/rest/travel/opponent-adjusted-form).

The 3-look cap counts **every scored look in that family across ALL sample windows, seasons, and date ranges**. Opening an older or newer historical window, a different season, or a shifted date cut does **not** reset the cap. That window-hop was how forever2 turned option (b) into 18 NBA game-winner replays (R1462–R1479) on 2024–26 down to 2006–07.

A **sample** (fixed set of sides/games) can still be tracked on its own, but a closed family may not be reopened by inventing a new sample_id for the same sport, target, and feature idea.

After 3 scored looks in a family: **CLOSED**. Do not run a new variant, cap, shrink, sensitivity, or new window on it, even if labeled "no promotion" or "historical only". Registration after closure is allowed only to preserve the audit trail.

The Nov 30 override still holds: do not make a round's main test a historical box-score replay.

## Exhausted families (as of 2026-12-04 5:35 AM PT)

| family_id | sport | target | feature idea | status | notes |
|---|---|---|---|---|---|
| `nba|game_winner|elo_form_rest_travel_oppadj` | NBA | game-winner (home win / moneyline) | Elo, trailing form, rest, back-to-back, travel, opponent-adjusted form (the R1462–R1464 candidate and its windowed repeats) | **EXHAUSTED / CLOSED** | 18 historical window-hop looks in R1462–R1479; one additional registered look scores the frozen R1464 candidate on 2026–27 DK closes (`NBA-R1464-2026-27-DK-CLOSE-HOME-WIN`). After that look, no further NBA game-winner historical replays or new windows. |
| `PROP-TAIL-NOV6-27` and the Nov 19–27 p>90% player-prop sample | player props | p>0.90 tail cap/shrink | **CLOSED** (sample rule; still closed under the family rule) | New tail tests only on never-looked legs settled after Dec 1. |
| `NBA-PTS-84`, `CBB-DEC1-SHADOW`, `NFL-REC-94` | as in LEDGER.md | **CLOSED** at the sample level | unchanged |

## Tracked families (not yet exhausted)

| family_id | sport | target | feature idea | scored looks | status | notes |
|---|---|---|---|---:|---|---|
| `ncaab|game_winner|elo_margin_rest` | NCAAB | game-winner (home win / moneyline) | Elo, capped square-root margin, rest | 2 | **OPEN (2 of 3)**; not flagged at cap | Copied 2026-12-04 from `19e3862f8` into `FROZEN_LOOKS.jsonl` and `LEDGER.md`. Look 0 is a Dec 4–5 forecast freeze (not scored). Looks 1–2 are the 49-game near-tip and 6,862-game retrospective market tests (model worse on both). One scored look remains. Do not rescore those samples or hop windows. After one more scored look: CLOSED. |

## How to register

Register a look **before** scoring. Use a stable `sample_id` and a `family_id` (`sport|target|feature_idea`). Check family closure first: if the family already has 3+ scored looks, do not open a new window.

Files in this directory matching `NBA_R14*` are the 2026-12-04 window-hop canary (post-fix baseline: 16 files). New NBA game-winner historical ledger files must not appear after the 5:35 AM PT BRIEF fix. The one authorized 2026–27 R1464 market look uses a filename that does **not** match `NBA_R14`.
