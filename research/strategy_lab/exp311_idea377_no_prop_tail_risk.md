# Exp 311 — IDEA-377 + V-377a: Single-Event (1+) vs Multi-Event (3+/4+) NO Player-Prop Tail Risk (0.85–0.95)

- **Dates:** `2026-12-03` to `2026-12-22` (`16` slate days overall; **`6` days `TOO SHORT`** for `threshold == 1` in `0.85–0.95`).
- **Exclusions:** Explicitly excluded `316` `scalar` rows in `results.jsonl` and `526` `void_scalar` tickers in `settle_status_cache.jsonl` (DNP scalar guard).
- **Strongest counterargument:**
  1. In `0.85–0.95`, `threshold == 1` (`1+`) NO props are **ultra-rare (`n = 9` across `6` days, `TOO SHORT`**: `8` `KXNBA3PT` + `1` `KXNHLPTS`; `0` `KXNBAAST/PTS/REB`). Although those 9 legs hit only `5/9 = 55.56%` vs `89.89%` ask (`-34.33pp`, taker ceil ROI `-38.87%`), the matched `series + 1c ask bin` difference (`+33.86pp`, `dCI [+2.27pp, +83.76pp]`, `gCI [+2.03pp, +68.49pp]`, `p = 0.039`) **FAILS BH/Holm multiplicity (`BH q = 0.096`, `Holm q = 0.273`)** and collapses to `+10.33pp` `[-10.52pp, +38.24pp]` (`p = 0.343`, `BH q = 0.381`) when widened to `0.80–0.95` (`n_thr1 = 19`).
  2. **Absolute fee-adjusted ROI of `threshold >= 3` NO is STILL NEGATIVE:** `n = 3,477` (`16d`), hit rate `89.13%` vs mean ask `90.04%` (`-0.91pp`), taker ceil ROI **`-2.10%`** `[-3.08%, -1.20%]` (exact taker `-1.69%`, exact maker `-1.18%`, ceil maker `-2.10%`). Even `threshold == 2` (`n=902, 16d`) is `-1.08%` ceil taker / `-0.16%` exact maker.
- **Confidence:** **High** that `threshold >= 3` NO is negative EV on real asks; **Low** on the exact magnitude of the `1+` penalty (`n = 9`, `TOO SHORT`).

## V-377a: `KXNBA3PT` `1+` NO by Player Role (Prior-Only `<2026-12-03` Metadata)
- Role match rate: **`100.0%`** in `0.85–0.95` (`8/8`) and `0.70–0.95` (`26/26`); **`94.1%`** across all asks (`732/778`).
- **`0.85–0.95`:** `8/8` (100%) are `C/PF` bigs (`0` `G/SF` wings) — and those 8 `C/PF` bigs hit only `62.5%` vs `90.5%` ask (`-28.0pp`, ROI `-31.69%`).
- **`0.70–0.95` (`n=26, 12d, TOO SHORT`):** `C/PF` bigs (`n=22`, `-13.64pp`, ROI `-18.30%`) performed **WORSE** than `G/SF` wings (`n=4`, `+23.75pp`, ROI `+28.21%`), diff `-37.39pp`.
- **All asks (`n=732` matched):** `C/PF` bigs (`n=49`, `-4.74pp`) vs `G/SF` wings (`n=683`, `-4.09pp`), diff `-0.65pp` `[-12.19pp, +8.43pp]` — **NO DIFFERENCE**.

## Verdict
- **IDEA-377:** **INCONCLUSIVE / FAIL (`TOO SHORT`, `BH q = 0.096`, negative absolute ROI `-2.10%` on `thr>=3` NO).** Worth watching as a defensive veto against `1+` NO props, not a positive-EV entry rule.
- **V-377a:** **FAIL / NO EDGE** (`C/PF` bigs are not safer than `G/SF` wings on `1+` threes NO).
