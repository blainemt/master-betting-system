# Round 1492 — NCAAB prospective scoring preparation

## Head-coach review
R1491 exposed a real ambiguity in a synthetic tie but stopped before joining a corrected selector to the gated scoring path. Earlier forecast captures are not executable prices, settled observations or a market edge. NBA R1462–R1479 also hopped windows around the family cap. The drill is to fix the selection path prospectively and keep the existing study sealed until every gate is met.

## Eligibility
The one authorized R1464 2026–27 NBA look was already registered and scored: 310 games, candidate / Elo / de-vigged DK-field log loss 0.62336 / 0.64255 / 0.59929; Holm-adjusted p=0.142 for each paired comparison and simultaneous game-clustered intervals include zero. The recorded timestamps do not establish that the DK-field prices were pre-tip closes. The game-winner family is closed; no replay or new window was run. See the [existing report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md).

No due and gate-met manager look was identified. The NHL initial assessments are scheduled no earlier than Dec 5 07:45 PT and Dec 6 noon PT; fwd_dec3 is sealed until Dec 4 noon PT. The [existing NCAAB plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) begins Dec 4 and requires at least 14 distinct Pacific game dates, 200 eligible settled games, all applicable seals released, overlap exclusions and registration before the look. Those conditions are not yet satisfied. No forward outcomes or performance were read. The closed Dec 1 shadow cohort and all sealed cohorts remain excluded under their rules.

## Preparation
[forward_adapter_decimal.py](forward_adapter_decimal.py) is an experimental copy of R1484's in-memory gated adapter. It ranks the selected sides using decimal arithmetic, forming NO complements in decimal before comparing edges. The R1491 synthetic tie, 0.7−0.6 versus 0.8−0.7, now chooses ticker A by the specified tie-break before settlement is requested. The existing scoring summary receives at most one chosen row per game and family. Synthetic tests also check a NO-side exact five-cent entry and verify that an unreleased-seal attestation stops all providers. Three tests passed with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_1492 -p 'test_forward_adapter_decimal.py' -v`.

The decimal convention uses the shortest decimal representation of the numeric predictor and source quote fields; that is a proposed representation for the calculation, not an amendment to the frozen plan. Independently review recorded precision, the predictor's floating-point output, quote normalization, source provenance, complete exclusions and serialization before any real score. The helper accepts caller-supplied attestations and is not proof of a real gate, seal release, registration, quote, fill, mapping or final settlement. It is not an authorized complete scorer, and the test fixtures contain no actual cohort data. The earlier helpers and frozen preregistration were not changed.

## Candidate ideas for independently eligible future work
Untested and unregistered: (1) timestamped lineup news versus ask repricing; (2) neutral-site identity errors; (3) displayed depth versus observed fill cost; (4) same-game spread/total dependence against actual combo quotes; (5) roster-change sensitivity of aged ratings. Each requires an open family, a prospective plan, eligible timestamped data and an unsealed registered look.

## Scoreboard and next action
New scored games / Kalshi-ask comparisons / forward legs / 750x+ paper tickets / hits: **0 / 0 / 0 / 0 / 0**. New loss, calibration, Holm-adjusted inference, ROI and fill-adjusted joint EV are unavailable. No promotion, bet, order, RFQ, live database write, protected-process change or protected-file edit. Available disk was about 24.3 GiB; this round created no bulky derived file suitable for compression, and the active loop log was left alone. No files were deleted.

At or after noon PT, assess fwd_dec3 against its own gates and seals. This is the explicitly permitted pre-noon NCAAB forward preparation, not a scored economic test. No additional preregistration or report-only commit was made under the close-as-many-as-you-open and no-score/no-commit rules.
