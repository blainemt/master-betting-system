# IDEA-121 / IDEA-122 (Exp 87 / Exp 88) — 2026-12-01 ~16:20 PT

Paper, read-only. A forced $1 parlay is required every slate; these tests only try to lose less, never claim a forced ticket is +EV. No builder or standing-order change. Rule freeze is exploratory / unregistered (registry 8 open, no surplus). Paper-trial watch from Exp 85 is dropped (paused on purpose Nov 29).

## IDEA-121 / Exp 87 — least-bad Exp 43 cells

Freeze window: event dates 2026-11-06..11-27 only (Nov 28-29 barred, Nov 30 held out). Same Exp 43 snapshot and fee, game-clustered B=2000 seed 59, from exp43_cache. IDEA-56 on every cell.

Ideas Bot 0.90-0.99 bands independently verified (exact match), 21 days / 311 games, 2026-11-06..11-27:

| band | n | r (fee-adj) | 95% CI |
|---|---:|---:|---|
| 0.90-0.93 | 4790 | −1.59 | [−2.50, −0.64] |
| 0.93-0.96 | 4769 | −2.18 | [−2.99, −1.42] |
| 0.96-0.99 | 7098 | −2.05 | [−2.52, −1.60] |
| ALL 0.90-0.99 | 16657 | −1.96 | [−2.44, −1.49] |
| 0.87-0.90 | 4478 | −1.76 | [−2.77, −0.71] |
| ALL 0.87-0.99 (construction pool) | 21135 | −1.92 | [−2.38, −1.46] |

Series on Nov 6-27, 0.87-0.99 (recomputed; Ideas log used Nov 6-30):

| series | n | games | days | r | 95% CI | least-bad? |
|---|---:|---:|---:|---:|---|---|
| KXNBAREB | 2990 | 158 | 21 | −1.14 | [−1.99, −0.25] | YES (CI upper −0.25 > −1.0) |
| KXNBAPTS | 2187 | 158 | 21 | −1.39 | [−2.61, −0.21] | YES (CI upper −0.21 > −1.0) |
| KXNBA3PT | 3255 | 158 | 21 | −2.10 | [−3.02, −1.18] | no |
| KXNBAAST | 2595 | 158 | 21 | −2.16 | [−3.17, −1.16] | no |
| KXNBASTL | 648 | 154 | 21 | −3.40 | [−5.76, −1.14] | no |
| KXNBABLK | 257 | 117 | 21 | −5.03 | [−9.23, −1.21] | no |
| KXNBAPRA | 404 | 133 | 21 | −9.39 | [−13.03, −5.98] | no |

Frozen exploratory rule: NBA prop series, n_days ≥ 14, fee-adj r CI upper > −1.0 on this table. Eligible construction set: **KXNBAPTS, KXNBAREB**.

OOS on Dec 1+ settled props: **not yet scoreable**. No Dec 1+ graded NBA/NHL prop snapshots. Need public S−2h candles + settlements starting 2026-12-01, ≥ 7 nights, then compare eligible-series mean r vs the full 0.87-0.99 pool (win = ≥0.7 pts/leg better, CI excluding 0).

Shared-game check (3 open forced attempts, 15:40–15:41 PT Dec 1): T1a and T3a share LACPHX and UTAGSW. T2a (ATLMIA, MEMPHI, NYKCHI) shares none. Ideas Bot named all three; the overlap is T1a–T3a only.

## IDEA-122 / Exp 88 — forced-attempt ledger

3 tickets, 1 night (2026-12-01), all open, no legs_file. Score withheld until 30 tickets or 10 nights, all settled.

Unsettled running sums (not a score): sum(cal_EV_filled−1) = −0.057; sum(cal_joint) = 1.864269; sum(fill_yes_price) = 1.852; sum(stake_allin) = 3.0472.

CODEX_WORK_QUEUE.md has a NEW entry asking Bet Placer to write `legs_file` for forced attempts (and backfill these three). Strategy Lab did not change the placer.
