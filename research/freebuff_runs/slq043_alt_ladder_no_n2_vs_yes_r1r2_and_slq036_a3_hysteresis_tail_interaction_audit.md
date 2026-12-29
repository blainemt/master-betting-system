# SLQ-043 Alt-Ladder Shootout and A3 Hysteresis-Tail Audit

## Verdict
**NO EDGE / NOT A DEPLOYABLE FIX.** Confidence: **high**.

The strongest counterargument holds: lowered alt rungs may improve feasibility, but the available real-ask F3 evidence is too short for the preregistered gate and does not establish positive net ROI. The A3 interaction likewise does not establish dominance over both A0 and drawdown-matched ConstKelly under the registered stress grid.

## Guardrails
- No SQLite database was opened.
- ROI is reported only for real-ask F3 source cells; translated synthetic fair rows are diagnostics only.
- F3 joins use parquet `game_date_pt` as slate date and a ticker join to finalized `results.jsonl`; Nov 28-29 are excluded.
- No maker ROI or EDGE claim is made; therefore no maker deployment inference is made.

## Part A
Joined F3 panel: `2026-12-03` to `2026-12-23`, `20` dates, `30239` settled tickers, `30240` joined rows. The quote log itself has `23` dates and `63874` tickers before settlement intersection.

| bucket | rung | filter | n | dates | mean ask | taker ROI | date CI |
|---|---:|---|---:|---:|---:|---:|---|
| MAIN_50_50 | R-1 | none | 24 | 10 | 0.765 | 0.063264221158958 | [-0.1916278998966522, 0.198407830655017] |
| MAIN_50_50 | R-1 | R4 | 2 | 2 | 0.735 | -0.33774834437086093 | [-1.0, 0.36986301369863017] |
| MAIN_50_50 | R-2 | none | 24 | 10 | 0.9358333333333334 | 0.01321585903083701 | [-0.06627052415341698, 0.06302454233799258] |
| MAIN_50_50 | R-2 | R4 | 17 | 9 | 0.9358823529411764 | -0.004975124378109444 | [-0.1091743095042266, 0.06382978723404255] |
| CONV_MODEL | R-1 | none | 2 | 2 | 0.735 | -0.33774834437086093 | [-1.0, 0.36986301369863017] |
| CONV_MODEL | R-1 | R4 | 2 | 2 | 0.735 | -0.33774834437086093 | [-1.0, 0.36986301369863017] |
| CONV_MODEL | R-2 | none | 2 | 2 | 0.915 | 0.08108108108108103 | [0.07526881720430102, 0.08695652173913039] |
| CONV_MODEL | R-2 | R4 | 2 | 2 | 0.915 | 0.08108108108108103 | [0.07526881720430102, 0.08695652173913039] |

The broad R1/R2 arms shown above have fewer than 14 dates and are therefore `TOO SHORT`; their positive point estimates cannot pass the edge gate. FBQ-409 separately records `f3_sport_taker_roi_positive: false`. Direct K=2/K=3 feasibility under the H29 surface is not recomputed here because the supplied panel does not contain a matched, architecture-labelled combo table; no feasibility or ROI number is fabricated.

## Part B
The supplied stream cache has [{'fold': 'F1', 'date_min': '2024-09-05', 'date_max': '2025-04-17', 'n_days': 189, 'n': 35900}, {'fold': 'F2', 'date_min': '2025-09-05', 'date_max': '2026-04-16', 'n_days': 186, 'n': 52543}]. SLQ-036 used `3000` paired paths, 5-date circular blocks, 365/730-day horizons, exact integer contracts and cent fees; its full grid has `9600` tests with BH<=0.05 in `4558` and Holm<=0.05 in `3962`.

The registered SLQ-036 verdict is **NOT DEPLOYABLE**. The A3-vs-A2 tail interaction is not sufficient to satisfy the stronger preregistered requirement of strict A3 dominance over A0 and exact drawdown-matched ConstKelly in both folds under the empirical H29 and ask-gap stresses.

## Reproduction
Run `python3 research/freebuff_runs/slq043_alt_ladder_no_n2_vs_yes_r1r2_and_slq036_a3_hysteresis_tail_interaction_audit.py`. It writes only the requested compact JSON and Markdown outputs.
