# Addendum 1 to PREREG_SEGMENTS.md — experience column correction

Written 2026-12-16 ~8:05 PM PT.

What happened: the first run (saved as results_run1_wrong_column.json) used `home_prior_games` / `away_prior_games`
as the prereg named them. Those columns are the rating's prior-count, which includes carried-over prior-season
games (median ~32-33 on every 2027 date, including Nov 1 when season games played = 0). So run 1 put 510 of 514
winner games in the "9+" bin and did not measure experience. The prereg's stated intent was
"season-to-date prior games".

Correction: experience m = `min_games` from the same features file, which equals
min(home_games, away_games) for all 2,475 season-2027 rows (season-to-date games played). Bins unchanged:
0-2, 3-5, 6-8, 9+. Markets, custody, metrics, verdicts and multiplicity unchanged.

Disclosure: run 1 schedule-type (CONF / NONCONF_D1 / VS_NOND1) results were seen before this addendum. They do
not depend on the experience column and are not changed. The corrected experience-bin results had not been
computed when this addendum was written. Run 1 experience cells are void.
