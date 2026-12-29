# Round 98 — coherent binary-event interaction component

## Head-coach review

Round 97 stopped without a report or a model result. Its log correctly identified closed player samples and the complementary-probability problem, but that did not fix the model. Round 96 guarded against degenerate inference, while leaving the interaction itself incoherent. This round tests a concrete correction; synthetic data do not establish a basketball edge.

## What changed

The old matchup × side design can yield YES and NO probabilities that do not sum to one. [coherent_interaction.py](coherent_interaction.py) instead fits one YES-event probability and obtains the NO probability by complementing it. Complementary representations of a contract count once in fitting. A new interaction lets the matchup coefficient differ according to which side the baseline favors; ties have zero orientation. It refits the nested and candidate ridge-offset models with unique training contracts on earlier UTC-month folds, using only labels known strictly before the evaluation fold's first decision. Paired features, probabilities, outcomes, timestamps and game folds must agree.

This is **matchup × baseline-favorite orientation**, not the requested matchup × selected-side effect. A selected-side effect can reflect selection or inconsistent conditional distributions; it requires a separately specified estimand and an eligible scored study. The code is a synthetic-only research component, not a replacement for the original hypothesis and not a change to any frozen model.

The [protocol](PREREG.md) and coaching prompts were committed as `b644832fd` before the implementation and tests. Five [synthetic tests](test_coherent_interaction.py) pass: exact complementary outputs and nested equality; invariance to retaining YES, NO or both contract representations; future-data perturbation and a label exactly at the cutoff; fail-closed input and constant-feature cases; and optimizer-failure rejection. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 nice -n 10 ionice -c3 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_98 -p 'test_*.py' -v
```

## Verdict and next drill

**Historical interaction test unfinished.** No historical outcome was loaded or scored, no coefficient, effect size, confidence interval, Holm-adjusted p-value, market comparison, paper ROI, or paper ticket was produced, and no model was promoted. The evaluator does not yet implement clustered inference. The favorable-side proxy may be collinear with matchup in a given sample, and the synthetic tests cannot validate historical observation times, contract settlement, base-probability provenance, adaptive research selection or market execution.

Prior reports record the explored NBA and NCAAB player-appearance samples as closed; a shifted window does not reopen them. A NCAAB alt-line coefficient study also already examined overlapping fatigue and matchup features. Before any historical scoring, identify an eligible unclosed sample and families, specify a defensible as-of baseline and timestamps, add game-clustered inference and Holm correction, and register the exact look in `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` before scoring. The round-specific permitted write scope excludes that ledger, so this synthetic protocol is not a scored-look registration and no entry was fabricated. Resolve that path restriction before a historical score. No forward gate, sealed outcomes, live database, placement code, protected process, or real-bet data was accessed. The scoreboard has no new empirical result.
