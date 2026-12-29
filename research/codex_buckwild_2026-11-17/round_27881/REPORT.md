# Round 27881 — halftime scoring study stopped on missing finals

## Head-coach review

R27880's hash transcription error stopped its study before scoring. Its report also missed R27799: that was already the third scored look on the punter-appearance sample, after R27790 and R27791. The sample is **closed**, and the R27880 attempt was not eligible to score it. The aborted attempt did not consume a fourth scored look. The [ledger correction](../../codex_manager/look_ledger/NFL_R27880_PUNTER_SAMPLE_CORRECTION.jsonl) preserves the finding without changing prior registrations.

Across prior rounds, repeated status reports, closed-sample reuse, exposed history, weak comparators and missing price custody have not established an executable edge. Individual substantive critiques of every prior report remain unfinished. The [preregistration](PREREG.md) lists five ideas and selects one remaining-scoring equation.

## Result: unscored

The planned comparison asks whether a halftime tie improves a forecast of at least two second-half goals over a historical pooled forecast. The protocol and planned look were committed as `78d727386`, followed by the [implementation](study.py) and synthetic tests in `1678f823b`, before the source was fetched.

The one attempt **aborted before forecasts or outcome scores were calculated**. The 2024–25 Italian source has **10 of 380 fixtures without final scores**, violating the preregistered rule requiring every final score. The first three season files each contain 380 fixtures with a final-score key; that metadata check does not certify their scores or coverage. The original raw responses are retained as small compressed files with hashes below. The [abort ledger record](../../codex_manager/look_ledger/SOCCER_R27881_HALFTIME_STATE_ABORT.jsonl) formally closes this attempt unscored; do not repair or rerun the protocol. The integrity gate worked, although the implementation reported the missing field as a Python `KeyError` rather than a more informative validation error.

| Source season | SHA-256 of uncompressed response |
|---|---|
| 2021–22 | `a3e94b23cac768e4191e99312f4d48471c4000c5c2fe766b0325cee935754061` |
| 2022–23 | `d775fdd375af6998233fbfcd5b33d176cb9d016a981682626c5ce2f95b0c2f88` |
| 2023–24 | `47734fc8d2ec34c5529ca814c97d1c86ecddc4a2c8095506d9b12f29cb283308` |
| 2024–25 | `7d9bb936de3ccaeec54d57371512a58a5eeb21277e7d5f0882911a834d22b659` |

Three synthetic tests passed for same-date isolation, the fixed forecast arithmetic, invalid schedule rejection and identical-probability scoring. They did not exercise a missing final-score key. No model or market Brier, log loss, confidence interval, Holm p-value, reliability, paper ROI, 750x+ ticket or paper hit was produced. The abort says nothing about the underlying hypothesis. No model is promoted or wired live.

## Scope and scoreboard

The clock, NHL v2/v3 and player-line reliability tasks have prior completed reports in R27761, R27760 and alt-line lane R74. The as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its existing gates; they were not checked, waived or retired. No fwd_dec3 gate, sealed outcomes, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed. This single-item round did not perform a broad regrade.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the unscored attempt; no old market metrics are changed. Before fees, gross break-even is 0.1333% at 750x and 0.1000% at 1000x; the attempt provides no estimate of either ticket's chance or actual fill. Disk was about 5 GiB free, below the requested 25 GiB threshold. The source files total under 20 KiB compressed; this round produced no bulky completed derived file to compress and deleted nothing.
