# Shrink evaluation

Status: rejected_candidate; not promoted. Current remains v1.
Frozen preregistered policy; no evaluation tuning. Read-only snapshot of locally graded pregame picks.

3362 unique event/leg outcomes, 28 games; development 21 games,
held out 438 legs / 7 games.
Game dates and counts: {"2026-10-21": 2115, "2026-10-22": 1247}.

Held-out v1 LL 0.65635785; shrink LL 0.65552946.
Paired clustered bootstrap: {'pass': False, 'diff': -0.000828393286126967, 'ci95': [-0.0018341788531530592, 0.00035379159164719483], 'games': 7, 'dates': 1, 'reason': 'mean diff -0.00083, 95% upper +0.00035, 7 games, 1 slate date(s)'}.

89%+ v1: {'n': 0, 'wins': 0, 'hit_rate': None, 'wilson95': None}; candidate: {'n': 0, 'wins': 0, 'hit_rate': None, 'wilson95': None}.
Full Brier, bins and main/alt/history subgroup results are in results.json.

History coverage: Frozen history coverage: {'low': 0, 'established': 0, 'unknown': 3362}. Unknown is never imputed. History retest waits for sufficient new graded freezes across >=2 dates.
Main means raw fair .40–.60, not a verified
DK standard line. Raw fair inversion assumes .85 when a shrink flag is missing.
Event clusters are disjoint across development and holdout. Limited dates and
correlated legs limit confidence; no live forecast or frozen pick was rewritten.
