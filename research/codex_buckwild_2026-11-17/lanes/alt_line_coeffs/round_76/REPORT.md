# Round 76 — quarterback passing-yard distribution: prepared, not scored

## Head-coach review

Round 75's sack model improved on a simple historical baseline, but its 1+ sack forecasts were overconfident and no executable prices were available. A retrospective score cannot establish a ticket edge. This round specifies a different passing-yard distribution test and builds a guarded runner, but **the requested historical test is not complete**.

## What is ready

The idea bank proposes heteroscedastic gamma prop models. [PREREG.md](PREREG.md), committed as `f5837c479`, fixes a comparison of gamma and normal passing-yard forecasts with the same prior-only mean and fixed relative standard deviation. The two thresholds and four Brier/log-loss comparisons are fixed, with game-clustered intervals and Holm correction. This is a new target but shares the apparent QB-game sample used for the attempts and sack studies; conservatively, scoring would consume the third and final look on that sample. The retrospective data are exposed, and a result would not by itself establish an edge.

[study.py](study.py) implements the fixed analysis and refuses to open any historical inputs unless a matching PLANNED entry is present in the shared ledger. Three synthetic tests passed, covering prior-only histories, duplicate exclusion, score probabilities, multiplicity, and refusal to read data without registration. A direct execution also stopped at that guard. No historical passing-yard outcomes were read or scored; there is no effect size, confidence interval, model score or market comparison for this proposal.

## Why scoring stopped

The round's explicit write scope permits work only in `round_76` and appends to FEATURE_LOG, IDEAS_BANK or SCOREBOARD. The look-ledger rule requires a pre-score registration in `research/codex_manager/look_ledger/`, outside that scope. Writing a local record would not update the shared look ledger, so the look was not registered and no score was run. The script is intentionally blocked until a process authorized to write there registers family `nfl|qb_passing_yards|gamma_vs_normal_fixed_cv`, sample `nfl_qb_appearances_2024_2025_historical`, and the conservative third sample look. Recheck current family/sample counts before registering, and do not score if another process has closed either. This is a scope conflict, not a claim that a gate has passed.

The already-open as-of coefficient protocol remains unfit and unscored here; its frozen note requires 30 distinct captured slates before fitting. The completed NHL v3, college live-clock, and player-line reliability work were not rerun. No fwd_dec3 gate, sealed outcomes, live DB, protected process, placement code, or real-bet file was accessed. No model was promoted. Market log loss, ask-based paper ROI, fill-adjusted 750x/1000x ticket value and paper hits are unavailable; no new ticket was built.
