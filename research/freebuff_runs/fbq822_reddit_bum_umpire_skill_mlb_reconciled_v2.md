# FBQ-822 reconciled v2 — BUM-style umpire skill and MLB strikeout/walk/total legs

**Verdict: INCONCLUSIVE.**

## Strongest counterargument
The 2026 real-Kalshi test is unfavorable: the market-scored C10 SELL-chain candidate is worse than midpoint on both proper scores and loses money after exact taker fees. The isolated C11 BUM candidate has not been market-scored, and the required historical F1/F2 real-vig baseline is absent.

## Reconciliation and scope
The pre-existing FBQ-822 report/JSON state that there are zero Kalshi rows, but a separate saved 2026 KXMLBKS audit contains a real pre-tip quote panel. This version reconciles that evidence without modifying the pre-existing files. The panel is 2026 seasonal MLB data; MLB-specific Dec-2026 quote/results rows remain zero.

The central qualification is model identity: the supplemental market CSV calls its probability `p_model_bum`, while its generating audit identifies the scored variant as **C10 SELL-chain**, not isolated **C11 BUM Raw**. Thus this is a valid adverse market diagnostic for the SELL-chain proxy, not a direct market test of pure BUM skill.

## Data and method
- Existing pitch-level rebuild covers 2023–2026; the main walk-forward reports 48 outcome/score cells with one date-clustered BH/Holm family.
- Per-pitch geometry uses ball-touch distance and edge/side difficulty curves; umpire-level BUM/CALL/SELL/tilt use prior seasons for downstream features. 2026 original pre-challenge ABS calls are unavailable.
- Supplemental 2026 Kalshi panel: 16,868 side rows, 9,162 contracts, 2,375 games, 184 ET dates (2026-03-25 to 2026-09-27), pre-tip spread ≤5¢, ask 35–70¢, DNP excluded.
- Prices are real Kalshi bid/ask; score baseline is side midpoint. No translated_main_fair or synthetic ask was used.

## Findings
- **C10 SELL-chain vs Kalshi midpoint:** Brier gain (market score − model score) -0.02736, date-cluster 95% CI [-0.03127, -0.02333]; log-loss gain -0.07607, date-cluster 95% CI [-0.08976, -0.06269]. Negative values favor the market.
- **C10 selected taker arm:** n=7,142, stake=$3,846.91, P/L=$-315.91, ROI=-8.21%; date-cluster 95% CI [-10.81%, -5.47%], game-cluster CI [-10.91%, -5.51%]. These are C10 diagnostics, not a C11 BUM ROI claim.
- **High-price tail:** among ask 85–99¢ sides, prior-only BUM-tercile high-minus-low success difference -0.702%, date-cluster CI [-2.319%, +0.842%] (not significant).
- Outcome-only C11 BUM K candidate exists across F1/F2/F3 (3 fold rows), but the main study's full family has 3 BH improvements / 21 BH-significant harms and does not provide direct F1/F2 market-price comparisons.
- Discovery sweep tested pitcher location-adjusted deception (C3), outside-edge tilt × pitch-mix exposure (C12), SELL × day/night (C13), and a 2026 post-ABS-period SELL attenuation (C14). C12 did not survive in any fold; C13’s F1 gain did not replicate in F2/F3; C14 was not significant. Catcher-adjusted deception was not available as a separate identified feature.
- Walks and game totals have outcome-only candidate diagnostics; MLB total/F5 market legs were not available for the requested tail market test.

## Stability diagnostic
| transition | shrunk BUM r | shrunk SELL r | raw CALL r | raw SELL r |
|---|---:|---:|---:|---:|
| 2023_to_2024 | 0.71 | 0.543 | 0.684 | 0.518 |
| 2024_to_2025 | 0.69 | 0.473 | 0.612 | 0.462 |
| 2025_to_2026 | 0.627 | 0.425 | 0.55 | 0.439 |

## Pass/fail and interpretation
- **EDGE:** fails. No F1/F2 B1 real-vig baseline, no isolated C11 BUM market comparison, and the available C10 market arm has negative score gains and negative post-fee ROI.
- **DEPLOYABLE FIX:** fails. No dual-baseline, multiplicity-adjusted predictive/risk improvement was demonstrated.
- **Overall: INCONCLUSIVE**, because the required dual-baseline evidence for the isolated BUM hypothesis is incomplete. The observed 2026 C10 result is a clear negative diagnostic, not proof that all BUM variants have no effect.

## Artifacts and safety
- Reconciliation script: `fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2.py`
- Metrics: `fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2.json`
- OOS predictions: `fbq822_reddit_bum_umpire_skill_mlb_reconciled_v2_preds.csv` (16,868 C10 F3 side rows; ET date; real Kalshi ask/mid; B1 blank).
- Five-line findings summary: `MASTER_FINDINGS_fbq822_reconciled_v2.md`. `MASTER_FINDINGS.md` was preserved because it is tracked and already has another uncommitted change.
- Read-only derived inputs only; no SQLite opened/written, no network/trading/live process, no secrets, no maker-ROI claim, no git commit/push.
