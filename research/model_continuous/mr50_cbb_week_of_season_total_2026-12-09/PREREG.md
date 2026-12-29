# MR-50 PREREG — does early December run under the CBB book close every season? (IDEA-338, Ideas run 127)
Written Dec 9 2026 ~11:15 PM PT, committed BEFORE any actual-minus-close value is computed by bin or season. PAPER ONLY. Read-only on data/cbb/closing_lines.parquet and games.parquet. Not a duplicate of Strategy Lab Exp 288 (forward three-arm test of centring *model* totals on the close); this asks whether the close itself has a calendar bias in past seasons.

## Already looked at (coverage only, no outcome-by-bin)
closing_lines.parquet has one row per game (lowest `priority` already chosen), explicit_close only: 2024 5,445 games (ESPN BET 5,055; Caesars NJ 366, Caesars CO 14, Unibet 7, PointsBet 1, accuscore 2), 2025 5,763 (ESPN BET), 2026 5,748 (DraftKings 4,770; ESPN BET 978), 2027 1,701 (DraftKings; season to date). Season 2023 has no closes. All joined games are final. Game-level OT share (periods>2): about 5-6% per past season. Kalshi total-rung history exists only for 2026-27 (data/cbb/kalshi from Nov 2026), so there is NO past-season Kalshi rung or mid test; the held-out test is game-level. 2027 is in-progress, closes retrospective.
Caveat fixed now: the closes are retrospective provider values, book changes across seasons (ESPN BET 2024-25, mixed 2026, DraftKings 2027), so season and book are confounded.

## Data definition
Game universe: games.parquet joined to closing_lines on game_id, `final` true, home_score and away_score and total not null. close = `total` (lowest priority row per game). actual = home_score + away_score including overtime (OT share reported; also OT-excluded sensitivity). r = actual − close. Date = games.game_day (string date as stored; not re-derived).

## Bins (by game_day)
N1 Nov 1–14; N2 Nov 15–30; D1 Dec 1–9; D2 Dec 10–31; J Jan; F Feb; M Mar–Apr.

## Descriptive statistic
mean(r) per (season, bin) for seasons 2024, 2025, 2026, 2027(partial), and pooled 2024–26 per bin. CI: date-clustered bootstrap (resample dates with replacement within the cell; pooled: resample (season,date) clusters), 2000 draws, seed 20261203, percentile 95%. Also a game bootstrap for D1 per season. Reported: sign of D1 mean in each of 2024, 2025, 2026 ("reliably low" requires D1 < 0 in all three past seasons AND pooled date-clustered CI upper bound < 0). Sensitivities (descriptive): drop Dec 4 and Dec 8 of 2027; non-OT only; per-book (ESPN BET only; DraftKings only) means for D1 and for all-other bins; D1 minus (mean of all other bins) per season.

## Held-out test (game level, Normal predictive for the actual total)
Seasons 2024, 2025, 2026 leave-one-season-out: train on the other two, score the held-out season. Arms (all Normal with a training-only sd):
- A0: mean = close, sd0 = sqrt(mean(r²)) on training.
- A1: mean = close + mu (global training mean of r), sd1 = std of r on training. (Controls for level bias, so the calendar effect is separated from a general over/under bias.)
- A2 (week term): mean = close + off_bin, off_bin = mu + n_b/(n_b+500)·(m_b − mu), where m_b, n_b are the training mean and game count of bin b (500 is a fixed prior weight chosen for date-clustering, not tuned); sd2 = RMS(r − off_bin) on training.
Metric (precise): per-game negative log density of the actual total under the Normal, in nats; improvement = mean over held-out games of (NLL_A0 − NLL_A2) (positive = week term better). Secondary: same vs A1; Normal CRPS (A0 − A2). Pooled = mean over all 3 held-out seasons' games, each scored by its own LOSO model. CIs: date-clustered bootstrap over (season,date) clusters, 2000 draws, seed 20261203. Forward check (labelled not independent: Dec 1–9 2026-27 is the window that motivated the idea): fit on 2024–26 pooled, score 2027 games to date.

## Decision rule (from Ideas, made precise)
KEEP the week-of-season term only if ALL hold: (1) pooled mean(NLL_A0 − NLL_A2) ≥ 0.001 nats/game; (2) pooled mean(NLL_A1 − NLL_A2) ≥ 0.001 (the calendar adds beyond a global shift); (3) A2 beats A0 in at least 2 of 3 held-out seasons. Otherwise DROP. A KEEP is only a candidate for a model change if the pooled A0−A2 CI lower bound is also > 0; it does not alter any live model here. This is a test on the book close, NOT on our model's mean_total (no past-season mean_total/close pairs with known provenance are used); applying any offset to our model needs a separate check against the model mean. No promotion, no live changes.

## Counterarguments to address in REPORT
(a) The close may already price the calendar (then a past-season D1 offset ≈ 0 and A2 ≈ A0). (b) One December week is noisy: scout's date-clustered se 0.88 on −1.47, and −0.52 with Dec 4 and 8 dropped. (c) Season-start/rust effects appear in N1 not D1. (d) Book differences across seasons. (e) Bins and the 500 prior weight were fixed before looking; no other variants are scored. Multiple looks: primary cells = pooled A0−A2 (the one decision cell); everything else descriptive.
