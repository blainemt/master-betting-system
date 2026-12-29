# Live (in-game) leg status — READ THIS before counting any `live_ingame` leg as modeled

**Written:** 2026-12-09 ~1:05 AM PT (Live-Game Model). **Owner:** Live-Game Model. **Paper only.**

## Rule (Chief of Staff pass 2, approved by Blaine 12:40 AM PT Dec 9)

> **Every `live_ingame` leg is UNMODELED.** It stays UNMODELED until a registered live_p rule beats the Kalshi side ask on a **game-clustered Brier
> interval entirely below zero** (90% upper bound < 0, and the same for log loss), on at least 30 games and 150 first-observation legs, in that
> leg's (rule x series) cell, out of sample (legs considered after the protocol freeze, 2026-12-09T09:30:00Z). Protocol: `PREREG_live_p_scoring_v1.md`.

"UNMODELED" means: no calibrated model probability backs the leg. A cushion rule (score/clock margin) or the market price is not a model. Consumers
(Bet Placer, Pre-Flight, Leg Provenance Checker if created) should label such legs UNMODELED and must not treat `model_p` as a floor input.

## Current status by cell (as of this file)

| Cell | Rule id | Status | Why | Dec 8 unique live legs seen |
|---|---|---|---|---:|
| NBA ML / SPREAD / TOTAL | `clock_emp_v1` (frozen) | **UNMODELED** | Published and scored forward, but frozen v1 lost to the ask on 33 forward games (Brier model minus ask +.0454, 90% [+.0252, +.0640]; NOTES_2026-12-08). No OOS live leg scored yet. | 0 |
| NBA TEAMTOTAL | none | **UNMODELED** | No registered rule | 6 |
| NCAAB GAME / SPREAD / TOTAL / TEAMTOTAL | none (`live_gauss_ncaab_v1` design only) | **UNMODELED** | No model, no frozen artifact | 112 |
| NHL GAME / SPREAD / TOTAL | none (`live_pois_nhl_v1` design only) | **UNMODELED** | No model, no frozen artifact | 47 |
| NFL (any) | none | **UNMODELED** | No model; no in-game NFL games are tracked in the pools yet | 0 |
| Props (NBA/NHL player) | none | **UNMODELED** | Out of scope for the clock models | n/a |

Evidence for the gap: of 205 `live_ingame` rows (165 unique legs) in the three Dec 8 Bet Placer live pools, **0** could be priced by `clock_emp_v1`
(it only covers NBA ML/SPREAD/TOTAL). The ones Bet Placer actually surfaced were NCAAB (112 unique), NHL (47) and NBA team totals (6).
Dec 8 live losses on tickets FX1-FX3 were exactly this class (CHI@PIT o7.5 NO and DePaul by 21+ NO, per `research/bankroll_scaling/CHECKLIST.md`).

## Where the numbers live

- Rows: `research/live_game/live_p/YYYY-MM-DD.jsonl` (written every 5 min by cron from `research/live_snipe/*/fw_pool_live*.json`).
- Scores: `python3 research/live_game/live_p/score_live_p.py` writes `live_p/results/score_<PT time>.json`. Check `cells.primary_oos[*].gate_pass`.
- Registry: `live_p/RULES.json`. A rule id not listed there is not allowed to fill `model_p`.
- Capture logger and Kalshi as-of join coverage: `capture/README.md`, `capture/joined/coverage_latest.json`.

## What would change this file

Only a score file with `gate_pass: true` for a cell, written by `score_live_p.py` on OOS rows, and then only for that cell. Even then it means
"candidate beats ask on this leg class", not "bet it". Confidence that live_ingame legs are currently unmodeled: **very high** (verified in the pool files and
the registry). Confidence that a simple clock model will eventually beat the ask on these cushion-filtered high-price legs: **low** (frozen v1 lost on every slice
and the ask looks well calibrated at 85-97c; descriptive Dec 8 hit rates for unmodeled legs were 89-100% vs mean ask 92-93% on 4-58 legs per class, not evidence of edge).
