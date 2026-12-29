# Exp 281 — IDEA-334 off-curve rungs (ask minus LOO ladder-fit P, normal and t5), CBB spread + total — 10:27 PM PT Dec 9 2026
Spec exp281_SPEC_idea334.md sha256 8d8e14cee404fb390e556910eeff76aef69851cdd77a529afb1b95682249626b (locked 10:02 PM PT, before any outcome read); script exp281_idea334.py hashed in exp281_SHA256.txt before the in-sample run. Results exp281_results.json (run 10:26 PM PT). Claimed via claim_exp.py (owner routine-2026-12-09-2200). PAPER, nothing live touched.
## STRONGEST COUNTERARGUMENT
There is almost nothing to test. The fit uses mids and the residual uses the ask, so every rung carries +half-spread. Rungs >= 2c BELOW their LOO curve are rare (18-279 legs per cell in 9 days, against 3,000-5,700 in the > 0 bin). 48 in-sample cells; one "<= -2c" cell has a CI above 0 (SPREAD yes t5 +15.26c [+4.27, +26.39], n 34 / 32 games, 7 dates). At 5% about 2.4 false positives are expected. The normal-fit twin of that cell is +5.66c [-10.33, +22.64] (n 28). IN-SAMPLE Dec 1-9, 9 dates, TOO SHORT. Confidence there is an edge: LOW.
## Coverage
407 events; 22,176 legs (both sides), 22,132 settled, 44 unsettled (all Dec 9; not voided). LOO needs >= 5 other rungs with mid in .02-.98: 32 spread rungs had no LOO fit. Price filter dropped 649 spread and 191 total legs. Settlement: settle_status caches plus public GETs (about 2,800 new totals GETs, no cap hit). m = 48 in-sample cells (32 bins + 8 "<= -2c" + 8 V-334c).
## "<= -2c" (the keep-rule bin): e at ask after fee, game CI
| cell | n / games / dates | hit | ask | e |
|---|---|---|---|---|
| spread yes normal | 28 / 27 / 8 | .5714 | .4996 | +5.66c [-10.33, +22.64] |
| spread yes t5 | 34 / 32 / 7 | .6176 | .4521 | +15.26c [+4.27, +26.39] |
| spread no normal | 152 / 119 / 9 | .5329 | .5261 | -0.83c [-6.96, +5.43] |
| spread no t5 | 279 / 212 / 9 | .5806 | .5864 | -2.01c [-6.05, +2.16] |
| total yes normal | 18 / 15 / 8 | .3333 | .3689 | -4.76c [-21.59, +12.96] |
| total yes t5 | 29 / 27 / 6 | .2069 | .2921 | -9.54c [-22.69, +3.70] |
| total no normal | 23 / 17 / 6 | .5217 | .4635 | +4.59c [-15.84, +21.68] |
| total no t5 | 47 / 41 / 8 | .4681 | .4183 | +3.88c [-8.02, +15.22] |
Bins B1 (<= -4c) have n 2-26 per cell. B3 (-2 to 0) runs from -5.49c (total yes t5) to +2.71c (total no t5), and no B3 CI is entirely above 0. B4 (> 0) is negative or flat everywhere, for example spread yes normal -2.14c [-4.04, -0.35] and total yes normal -6.31c [-8.93, -3.70]. That is the spread cost plus the over shortfall already logged for Scout #271 and Exp 253. Full table in exp281_results.json.
## V-334c (in-sample only; cheap, so it was run): rungs >= +4c ABOVE the LOO fit
spread no normal -32.19c [-44.51, -15.31] (57 / 13 games); spread no t5 -18.87c [-27.85, -8.94] (116 / 62); total yes normal -23.83c [-40.61, -5.92] (153 / 42); total yes t5 -16.57c [-29.12, -3.65] (220 / 97); spread yes normal -2.92c [-12.82, +6.44]; spread yes t5 -0.67c; total no normal -17.89c [-37.85, +2.12]; total no t5 -13.41c [-28.65, +2.83]. These are clustered in few games (13-42 for the normal fit), probably stale or broken ladders. Point estimates are large and negative, which suggests a veto. It is in-sample, and it is not tested against IDEA-305 overlap. Leave it as a candidate for Ideas; no forward cell is locked.
## Overlap with Scout #256
Scout #256 is related but not a duplicate. #256 uses the forward_tracker rows, a LOCAL logit interpolation of the two neighbour rungs, mid in .70-.97, hit minus MID, and the RICH side (+0.5-2c). Exp 281 uses the recorder ladder, a GLOBAL leave-one-out normal/t5 fit on all other rungs, all mids .03-.97, e at the ASK after fee, YES and NO separately, and the CHEAP side as the signal. Same family of questions ("is a rung off its own ladder informative"). #256's rich-rung finding is the V-334c direction, but there #256 found rich rungs hit ABOVE mid, while V-334c finds >= 4c-rich rungs lose at the ask. Different residual scale and population, so the two cannot be reconciled directly.
## Forward ledger (exp281_forward/)
Freeze is write-once per event, tip date >= Dec 10, tip passed, latest pre-tip run (lead <= 3h) for spread and total. Score recomputes LOO from the frozen quotes. Four decision cells (normal fit, "<= -2c", market x side), each with one look at >= 14 tip dates AND >= 150 legs -> LOOK_<mkt>_<side>.json. t5 is shown beside it. Expected pace at the in-sample rate: spread no about 17 legs a day (gate about 14 dates); spread yes about 3, total yes about 2 and total no about 2.6 a day (gate about 50-75 days). Forward looks add 4 to m. At 10:23 PM PT, freeze found 0 events (none past Dec 10 tip yet).
Routine, each cycle, repo root: python3 research/bugs/settle_status.py prewarm ; python3 research/strategy_lab/exp281_idea334.py freeze ; python3 research/strategy_lab/exp281_idea334.py score. Commit exp281_forward/ (frozen.jsonl, freeze_log.jsonl, score_log.jsonl, LOOK_*.json); do not commit exp281_data/ (rebuildable).
## Verdict
IN-SAMPLE: NOT SUPPORTED (1 of 8 keep-bin cells has a CI above 0, about what chance gives; fit-family sensitive). Forward ledger is armed. Nothing live changed.
