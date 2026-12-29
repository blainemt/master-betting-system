# Exp 166 ADDENDUM: reporting-only items for the official forward look
Written Thu Dec 3 2026 ~11:35 PM PT. Separate file; the frozen spec exp166_FORWARD_SPEC_cbb_hit_vs_ask.md and exp166_FORWARD_SPEC_SHA256.txt are untouched. These items are DESCRIPTIVE only: they do not change the official sample, statistic, day-clustered CI, pass/fail rule, look date, or counting. Official call remains: d = hit minus mean ask, day-clustered bootstrap B 4000 seed 166, PASS if lo90(d) >= -0.01, SHORTFALL if hi90(d) < 0. Print date_min / date_max / n_days / n_games / n_legs on every row (IDEA-56).

Existing descriptive sub-row (already in EXPERIMENT_CYCLE_NOTE.md, Ideas Bot run 70): ML ask >= .90, labelled, not pass/fail.

## (a) Game-clustered CIs on every rate
The frozen spec's official CI is day-clustered. At the same look, also print a game-clustered bootstrap CI (resample games, B 4000, seed 166) for every rate already reported: hit, d, fee-adjusted r, and every descriptive sub-row (including ML ask >= .90). Same percentile points as the official (95% CI, one-sided 90% lo/hi). Label GAME-CLUSTERED, DESCRIPTIVE. Do not substitute them for the official day-clustered bounds when calling PASS / SHORTFALL / INCONCLUSIVE.

## (b) Split Exp 173's 'unrelated' class (share pace/margin vs truly unrelated)
At the same look date, report Exp 173 leg-level pair ratios (R_h and R_a, game-clustered, same mechanical pair classes as exp173_samegame_diffleg_dependence.py / exp173_PREREG_samegame_diffleg_dependence.md) with class (iii) UNRELATED split into:

- SHARE PACE/MARGIN: same-game pairs that share a scoring or margin channel but were called unrelated in Exp 173. Frozen definition: (player prop + game total), (player prop + spread), and (spread + total). (Spread vs ML stays in Exp 173 RELATED and is not moved.)
- TRULY UNRELATED: the remainder of Exp 173 UNRELATED (e.g. props of different players).

Same NEAR-INDEPENDENT / TOO THIN labels as Exp 173, for reporting only (not a new counted test).

Limit of the official Exp 166 sample: chalk_capture's CBB slice is GAME / SPREAD / TOTAL only (SERIES has NBA props, not CBB props). So the only SHARE PACE/MARGIN pair inside the official CBB chalk sample is spread + total (and, if both sides are present, that is what to print first). For prop + total and prop + spread, print a labelled EXTRA from the same PT window using (i) NBA/NHL/NFL chalk_capture prop legs (different sport, stated) and (ii) any CBB player-prop receipt legs Dec 4+ if they exist; if a source is empty, say so. Do not enlarge the official Exp 166 CBB sample.

## (c) Dog-NO vs fav-NO: already covered by Exp 177 / IDEA-226 — do not add a third split
Exp 177's IDEA-226 chalk EXTRA (exp177_FORWARD_SPEC_idea226.md, scored by exp177_idea226_look.py) already reports dog-NO vs fav-NO on CBB spread NO legs from chalk_capture, window Dec 4-17, look Fri Dec 18 2026 7:00 AM PT, tight books (ask - bid <= .05), snapshot nearest 5 h before occurrence, favourite by the older chalk heuristic, labelled EXTRA, counted 0, cannot pass or fail IDEA-226's primary (which is receipt legs).

That is the same capture process and the same start date as Exp 166. Effective ask floors coincide: Exp 166's spec says ask >= .80, but capture.py floors at .88, and IDEA-226's chalk EXTRA uses .88 for that reason. The official Exp 166 spread look is likely the same 14 PT nights (Dec 4-17) if it is taken at the first date the 14-day gate binds.

Differences to keep in mind (not a reason to re-score): IDEA-226 chalk is spread-NO only (not ML, not totals, not YES); favourite rule is the chalk heuristic, not the Exp 177 receipt main-line rule; if Exp 166's look for a type lands on a different date (ML may wait for 400 legs), cite the IDEA-226 chalk EXTRA as-is and do not invent a second dog/fav pass rule on the Exp 166 sample.

So this addendum does NOT add a dog-NO vs fav-NO sub-row to the Exp 166 look. At the Exp 166 look, cite exp177_idea226_look_results.json (chalk EXTRA) for that split.

## Files
This addendum: exp166_ADDENDUM_blindspots_reporting.md (hashed below). Frozen spec and its SHA file are not modified. Cycle note: a line points the Exp 166 look here.
